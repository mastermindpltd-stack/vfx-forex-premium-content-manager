"""Manual-first daily content orchestrator.

This pipeline consumes a pre-verified ContentBrief. It does not turn unverified
news leads into claims, publish to Instagram, or schedule itself.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .copywriting import ContentBrief, OpenAIContentWriter
from .image_generation import OpenAIImageGenerator
from .packaging import DailyPack, PackageResult, package_daily_content
from .rendering import compose_instagram_asset
from .topics import is_recent_duplicate
from .normalize import normalize_topic


@dataclass(frozen=True, slots=True)
class PipelineResult:
    package: PackageResult
    feed_image_path: Path
    story_image_path: Path
    topic: str
    created_at: str


def load_history_items(path: str | Path) -> list[dict[str, Any]]:
    history_path = Path(path)
    if not history_path.exists():
        return []
    document = json.loads(history_path.read_text(encoding="utf-8"))
    items = document.get("items", [])
    if not isinstance(items, list):
        raise ValueError(f"History file must contain an items list: {history_path}")
    return items


def _atomic_json_write(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
        ) as handle:
            json.dump(document, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            temp_path = Path(handle.name)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def record_generated_pack(
    *,
    content_history_path: str | Path,
    topic_ledger_path: str | Path,
    topic: str,
    created_at: str,
    package: PackageResult,
    primary_language: str,
) -> None:
    """Persist generation history only after the ZIP has passed validation."""
    history_path = Path(content_history_path)
    ledger_path = Path(topic_ledger_path)
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {
        "version": 1, "items": []
    }
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {
        "version": 1, "items": [], "policy": {"lookback_days": 45}
    }
    history.setdefault("items", []).append({
        "topic": topic,
        "topic_cluster": normalize_topic(topic),
        "created_at": created_at,
        "zip_filename": package.filename,
        "zip_sha256": package.sha256,
        "primary_language": primary_language,
        "status": "generated",
    })
    ledger.setdefault("items", []).append({
        "topic": topic,
        "normalized_topic": normalize_topic(topic),
        "topic_cluster": normalize_topic(topic),
        "created_at": created_at,
        "zip_filename": package.filename,
        "primary_language": primary_language,
        "status": "generated",
    })
    _atomic_json_write(history_path, history)
    _atomic_json_write(ledger_path, ledger)


def build_character_prompt(topic: str, content_angle: str) -> str:
    return (
        "Edit the supplied approved DR.WOLF identity reference into a premium editorial "
        "portrait for the VFX FOREX brand. Preserve the same person's exact facial identity, "
        "facial proportions, skin tone, eye shape, hairstyle and beard. Change the outfit to "
        "a premium black luxury hoodie with subtle gold VFX FOREX chest embroidery. Keep a "
        "luxury dark trading studio with restrained metallic-gold accents and soft cinematic "
        "lighting. Place the subject in the upper half, with clean dark negative space in the "
        "lower half for separately typeset post/story copy. Do not add charts, price numbers, "
        "trading signals, extra people, watermarks, captions or other text. The editorial topic "
        f"is: {topic}. The content angle is: {content_angle}. The final image must remain "
        "photorealistic, clean and uncluttered."
    )


def run_daily_pipeline(
    brief: ContentBrief,
    *,
    writer: OpenAIContentWriter,
    image_generator: OpenAIImageGenerator,
    reference_path: str | Path,
    brand_directory: str | Path,
    reference_approved: bool,
    output_directory: str | Path,
    font_paths: dict[str, str | Path],
    content_date: date | None = None,
    topic_history: list[dict[str, Any]] | None = None,
    content_history_path: str | Path | None = None,
    topic_ledger_path: str | Path | None = None,
    approved_brand_assets: tuple[Path, ...] = (),
) -> PipelineResult:
    """Generate one linked feed/story pair and a validated ZIP from a safe brief."""
    brief.validate()
    pack_date = content_date or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    history = list(topic_history or [])
    moment = datetime.combine(pack_date, time(23, 59), tzinfo=ZoneInfo("Asia/Kolkata"))
    if is_recent_duplicate({"topic": brief.topic}, history, now=moment, lookback_days=45):
        raise ValueError("Topic is a duplicate of content generated within the last 45 days")

    draft = writer.generate(brief)
    if draft.primary_language not in font_paths and draft.primary_language != "english":
        raise ValueError(f"No licensed font path configured for {draft.primary_language}")
    font_path = font_paths.get(draft.primary_language)
    prompt = build_character_prompt(brief.topic, draft.content_angle)
    master = image_generator.edit_approved_character_reference(
        reference_path,
        prompt,
        brand_directory=brand_directory,
        reference_approved=reference_approved,
        size="1088x1936",
        quality="high",
    )

    output_root = Path(output_directory)
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vfx-daily-", dir=output_root) as temp_dir:
        staging = Path(temp_dir)
        feed_path = staging / "post.png"
        story_path = staging / "story.png"
        compose_instagram_asset(
            master.image_bytes, draft, feed_path,
            asset_type="feed", font_path=font_path,
        )
        compose_instagram_asset(
            master.image_bytes, draft, story_path,
            asset_type="story", font_path=font_path,
        )
        daily_pack = DailyPack(
            draft=draft,
            feed_image_path=feed_path,
            story_image_path=story_path,
            sources=brief.source_references,
            verified_facts=brief.verified_facts,
            daily_research=(
                f"Topic: {brief.topic}\nContent angle: {draft.content_angle}\n"
                f"Market interpretation supplied: {brief.market_interpretation or 'None'}"
            ),
            reviewed_evergreen=brief.reviewed_evergreen,
            approved_brand_assets=approved_brand_assets,
            brand_directory=Path(brand_directory),
            brand_assets_approved=reference_approved,
            content_date=pack_date,
        )
        package = package_daily_content(daily_pack, output_root, topic_history=history)

    created_at = datetime.combine(
        pack_date, time(7, 0), tzinfo=ZoneInfo("Asia/Kolkata")
    ).astimezone(UTC).isoformat().replace("+00:00", "Z")
    if content_history_path is not None and topic_ledger_path is not None:
        record_generated_pack(
            content_history_path=content_history_path,
            topic_ledger_path=topic_ledger_path,
            topic=brief.topic,
            created_at=created_at,
            package=package,
            primary_language=draft.primary_language,
        )
    return PipelineResult(package, package.zip_path, package.zip_path, brief.topic, created_at)
