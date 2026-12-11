"""Daily content ZIP packaging with exact asset QA and duplicate-topic protection."""
from __future__ import annotations

import hashlib
import io
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .copywriting import ContentDraft, SourceReference, VerifiedFact
from .rendering import validate_instagram_asset
from .topics import is_recent_duplicate


@dataclass(frozen=True, slots=True)
class DailyPack:
    draft: ContentDraft
    feed_image_path: Path
    story_image_path: Path
    sources: tuple[SourceReference, ...]
    verified_facts: tuple[VerifiedFact, ...]
    daily_research: str = ""
    reviewed_evergreen: bool = False
    approved_brand_assets: tuple[Path, ...] = ()
    brand_directory: Path = Path("brand")
    brand_assets_approved: bool = False
    content_date: date | None = None


@dataclass(frozen=True, slots=True)
class PackageResult:
    zip_path: Path
    filename: str
    entries: tuple[str, ...]
    sha256: str


REQUIRED_ENTRIES = {
    "00_DAILY_CONTENT_GUIDE.txt",
    "01_INSTAGRAM_POST/post.png",
    "01_INSTAGRAM_POST/caption.txt",
    "01_INSTAGRAM_POST/language_variants.txt",
    "01_INSTAGRAM_POST/source_references.txt",
    "04_BRAND_ASSETS/",
    "02_INSTAGRAM_STORY/story.png",
    "02_INSTAGRAM_STORY/story_text.txt",
    "02_INSTAGRAM_STORY/source_references.txt",
    "03_RESEARCH/daily_research.txt",
    "03_RESEARCH/verified_facts.txt",
    "03_RESEARCH/source_urls.txt",
}


def _effective_date(content_date: date | None) -> date:
    return content_date or datetime.now(ZoneInfo("Asia/Kolkata")).date()


def _references_text(sources: tuple[SourceReference, ...]) -> str:
    if not sources:
        return "Reviewed evergreen educational content; no current-market source claims.\n"
    return "\n".join(
        f"[{item.source_id}] {item.publisher}\nURL: {item.url}\nPublished: {item.published_at}"
        for item in sources
    ) + "\n"


def _validate_pack(pack: DailyPack, history: list[dict[str, Any]], pack_date: date) -> None:
    if not pack.draft.topic.strip():
        raise ValueError("Daily pack topic is required")
    if not pack.feed_image_path.is_file() or not pack.story_image_path.is_file():
        raise FileNotFoundError("Both feed and story image files must exist")
    validate_instagram_asset(pack.feed_image_path, asset_type="feed")
    validate_instagram_asset(pack.story_image_path, asset_type="story")

    source_ids = {item.source_id for item in pack.sources}
    claim_ids = {item.claim_id for item in pack.verified_facts}
    if not set(pack.draft.source_ids_used).issubset(source_ids):
        raise ValueError("Draft references a source missing from the daily pack")
    if not set(pack.draft.claim_ids_used).issubset(claim_ids):
        raise ValueError("Draft references a claim missing from the daily pack")
    if pack.verified_facts:
        if not pack.sources:
            raise ValueError("News-based packs require source references")
        for fact in pack.verified_facts:
            if not set(fact.source_ids).issubset(source_ids):
                raise ValueError(f"Verified fact {fact.claim_id} has missing source references")
    elif not pack.reviewed_evergreen:
        raise ValueError("A pack without verified facts must use a reviewed evergreen topic")

    moment = datetime.combine(pack_date, time(23, 59), tzinfo=ZoneInfo("Asia/Kolkata"))
    candidate = {"topic": pack.draft.topic}
    if is_recent_duplicate(candidate, history, now=moment, lookback_days=45):
        raise ValueError("Topic is a duplicate of content published within the last 45 days")

    if pack.approved_brand_assets and not pack.brand_assets_approved:
        raise PermissionError("Brand assets require explicit approval before packaging")
    brand_root = pack.brand_directory.resolve()
    for asset in pack.approved_brand_assets:
        resolved = asset.resolve()
        if not resolved.is_relative_to(brand_root) or not resolved.is_file():
            raise PermissionError("Only existing approved assets inside brand/ may be packaged")


def _language_variants_text(draft: ContentDraft) -> str:
    lines: list[str] = []
    for language in ("tanglish", "english", "hindi"):
        variant = draft.language_variants[language]
        lines.extend([
            f"[{language.upper()}]",
            f"Feed headline: {variant['feed_headline']}",
            f"Story headline: {variant['story_headline']}",
            f"Caption: {variant['caption']}",
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"
def _story_text(draft: ContentDraft) -> str:
    return "\n".join([
        draft.story_headline,
        draft.story_support,
        draft.story_takeaway,
        draft.story_cta,
        "",
        f"Question: {draft.poll_question}",
        f"Option 1: {draft.poll_options[0]}",
        f"Option 2: {draft.poll_options[1]}",
        "",
        "Caption:",
        draft.caption,
        "",
        "Hashtags:",
        " ".join(draft.hashtags),
        "",
        "Pinned comment:",
        draft.pinned_comment,
    ]) + "\n"


def package_daily_content(
    pack: DailyPack,
    output_directory: str | Path,
    *,
    topic_history: list[dict[str, Any]] | None = None,
) -> PackageResult:
    """Build and re-open the required date-named ZIP; never overwrite an existing pack."""
    pack_date = _effective_date(pack.content_date)
    _validate_pack(pack, topic_history or [], pack_date)
    filename = f"VFX_FOREX_{pack_date.isoformat()}.zip"
    destination_dir = Path(output_directory)
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / filename
    if destination.exists():
        raise FileExistsError(f"Daily ZIP already exists and will not be overwritten: {destination}")

    source_text = _references_text(pack.sources)
    guide = "\n".join([
        "VFX FOREX DAILY CONTENT PACK",
        f"Date: {pack_date.isoformat()} (Asia/Kolkata)",
        f"Topic: {pack.draft.topic}",
        f"Primary language: {pack.draft.primary_language}",
        f"Content angle: {pack.draft.content_angle}",
        "",
        "FILES",
        "- Instagram feed post: 1080 x 1350 PNG",
        "- Instagram story: 1080 x 1920 PNG",
        "- Caption, hashtags, pinned comment and poll copy",
        "- Research notes, verified facts and source URLs",
        "",
        "REVIEW",
        "- Check all source links and publication timestamps.",
        "- Review facts separately from market interpretation.",
        "- Review typography, spelling, branding and mobile readability.",
        "- Educational content only; not financial advice.",
        "- Human approval is required before publishing.",
    ]) + "\n"
    caption = pack.draft.caption + "\n\n" + " ".join(pack.draft.hashtags) + "\n"
    research = pack.daily_research.strip() or (
        f"Topic: {pack.draft.topic}\nContent angle: {pack.draft.content_angle}\n"
        f"Selection: {'reviewed evergreen' if pack.reviewed_evergreen else 'verified research'}"
    )
    facts = "\n".join(
        f"[{item.claim_id}] {item.text}\nSupporting source IDs: {', '.join(item.source_ids)}"
        for item in pack.verified_facts
    ) or "Reviewed evergreen educational content. No current-market claims."
    urls = "\n".join(item.url for item in pack.sources) + ("\n" if pack.sources else "")

    entries: dict[str, bytes] = {
        "00_DAILY_CONTENT_GUIDE.txt": guide.encode("utf-8"),
        "01_INSTAGRAM_POST/post.png": pack.feed_image_path.read_bytes(),
        "01_INSTAGRAM_POST/caption.txt": caption.encode("utf-8"),
        "01_INSTAGRAM_POST/language_variants.txt": _language_variants_text(pack.draft).encode("utf-8"),
        "01_INSTAGRAM_POST/source_references.txt": source_text.encode("utf-8"),
        "04_BRAND_ASSETS/": b"",
        "02_INSTAGRAM_STORY/story.png": pack.story_image_path.read_bytes(),
        "02_INSTAGRAM_STORY/story_text.txt": _story_text(pack.draft).encode("utf-8"),
        "02_INSTAGRAM_STORY/source_references.txt": source_text.encode("utf-8"),
        "03_RESEARCH/daily_research.txt": (research + "\n").encode("utf-8"),
        "03_RESEARCH/verified_facts.txt": (facts + "\n").encode("utf-8"),
        "03_RESEARCH/source_urls.txt": urls.encode("utf-8"),
    }
    for asset in pack.approved_brand_assets:
        entries[f"04_BRAND_ASSETS/{asset.name}"] = asset.read_bytes()

    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)

    with zipfile.ZipFile(destination, "r") as archive:
        names = set(archive.namelist())
        if not REQUIRED_ENTRIES.issubset(names):
            destination.unlink(missing_ok=True)
            raise ValueError("Daily ZIP is missing one or more required files")
        if any(name.startswith("/") or ".." in Path(name).parts for name in names):
            destination.unlink(missing_ok=True)
            raise ValueError("Daily ZIP contains an unsafe path")
        for member, asset_type in (
            ("01_INSTAGRAM_POST/post.png", "feed"),
            ("02_INSTAGRAM_STORY/story.png", "story"),
        ):
            from PIL import Image
            with Image.open(io.BytesIO(archive.read(member))) as image:
                expected = (1080, 1350) if asset_type == "feed" else (1080, 1920)
                if image.format != "PNG" or image.size != expected:
                    destination.unlink(missing_ok=True)
                    raise ValueError(f"Packaged {asset_type} image failed ZIP validation")

    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    return PackageResult(destination, filename, tuple(sorted(entries)), digest)
