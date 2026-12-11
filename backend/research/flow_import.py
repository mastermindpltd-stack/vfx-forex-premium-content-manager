"""Manual Google Flow export importer for VFX FOREX daily packs.

Google Flow is used outside GitHub Actions. The user exports a visual and adds it
to the repository; this module composes the approved copy, validates the images,
and packages the daily ZIP without calling a generative AI API.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .copywriting import ContentBrief, ContentDraft, validate_content_draft
from .packaging import DailyPack, package_daily_content
from .pipeline import load_history_items, record_generated_pack, sync_dashboard_snapshot
from .rendering import compose_instagram_asset
from .topics import is_recent_duplicate


def load_content_draft(path: str | Path, brief: ContentBrief) -> ContentDraft:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Draft file must contain one JSON object")
    return validate_content_draft(payload, brief)


def package_google_flow_export(
    brief: ContentBrief,
    draft: ContentDraft,
    *,
    flow_image_path: str | Path,
    output_directory: str | Path,
    font_paths: dict[str, str | Path | None],
    content_date: date | None = None,
    topic_history: list[dict] | None = None,
    content_history_path: str | Path | None = None,
    topic_ledger_path: str | Path | None = None,
    dashboard_public_directory: str | Path | None = None,
) -> Path:
    """Use a human-exported Flow image plus reviewed JSON copy to build the ZIP."""
    brief.validate()
    source_image = Path(flow_image_path)
    if not source_image.is_file():
        raise FileNotFoundError(f"Google Flow export not found: {source_image}")
    if draft.topic != brief.topic or draft.primary_language != brief.primary_language:
        raise ValueError("Draft topic/language must match the reviewed brief")
    font_path = font_paths.get(draft.primary_language)
    if draft.primary_language in {"tanglish", "hindi"} and not font_path:
        raise ValueError(f"A licensed font is required for {draft.primary_language}")
    if font_path is not None and not Path(font_path).is_file():
        raise FileNotFoundError(f"Configured language font not found: {font_path}")

    from PIL import Image
    with Image.open(source_image) as image:
        image.verify()
    background = source_image.read_bytes()

    from datetime import datetime, time
    from zoneinfo import ZoneInfo
    pack_date = content_date or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    history = (\n        list(topic_history) if topic_history is not None\n        else load_history_items(content_history_path) if content_history_path is not None\n        else []\n    )
    moment = datetime.combine(pack_date, time(23, 59), tzinfo=ZoneInfo("Asia/Kolkata"))
    if is_recent_duplicate({"topic": brief.topic}, history, now=moment, lookback_days=45):
        raise ValueError("Topic is a duplicate of content generated within the last 45 days")

    output_root = Path(output_directory)
    output_root.mkdir(parents=True, exist_ok=True)
    with __import__("tempfile").TemporaryDirectory(prefix="vfx-flow-", dir=output_root) as tmp:
        staging = Path(tmp)
        feed_path = compose_instagram_asset(
            background, draft, staging / "post.png", asset_type="feed", font_path=font_path
        )
        story_path = compose_instagram_asset(
            background, draft, staging / "story.png", asset_type="story", font_path=font_path
        )
        pack = DailyPack(
            draft=draft,
            feed_image_path=feed_path,
            story_image_path=story_path,
            sources=brief.source_references,
            verified_facts=brief.verified_facts,
            daily_research=(
                f"Topic: {brief.topic}\\nGoogle Flow image export: {source_image.name}\\n"
                f"Content angle: {draft.content_angle}"
            ),
            reviewed_evergreen=brief.reviewed_evergreen,
            content_date=pack_date,
        )
        result = package_daily_content(pack, output_root, topic_history=history)
        if dashboard_public_directory is not None:
            created_at = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
            sync_dashboard_snapshot(
                public_directory=dashboard_public_directory,
                package=result,
                feed_image_path=feed_path,
                story_image_path=story_path,
                topic=brief.topic,
                created_at=created_at,
                primary_language=draft.primary_language,
                content_date=pack_date,
            )
    if content_history_path is not None and topic_ledger_path is not None:
        record_generated_pack(
            content_history_path=content_history_path,
            topic_ledger_path=topic_ledger_path,
            topic=brief.topic,
            created_at=datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(),
            package=result,
            primary_language=draft.primary_language,
        )
    return result.zip_path
