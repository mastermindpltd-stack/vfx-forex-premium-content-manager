"""Local research utilities and manual daily content generation CLI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from .feeds import collect_configured_feeds, feed_items_to_dicts
from .image_generation import OpenAIImageGenerator
from .pipeline import load_content_brief, run_daily_pipeline
from .copywriting import OpenAIContentWriter
from .flow_import import load_content_draft, package_google_flow_export
from .auto_daily import run_auto_daily

ROOT = Path(__file__).resolve().parents[2]


def validate_source_registry() -> int:
    registry = json.loads((ROOT / "data/source_registry.json").read_text(encoding="utf-8"))
    sources = registry.get("sources", [])
    if not sources:
        raise ValueError("Source registry is empty")
    for source in sources:
        if not source.get("id") or not source.get("url") or not source.get("tier"):
            raise ValueError(f"Invalid source registry entry: {source!r}")
    return len(sources)


def fetch_feeds(output_path: Path) -> tuple[int, int]:
    items, errors = collect_configured_feeds(ROOT / "data/source_registry.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at_note": "Each item retains its publisher publication timestamp; this file creation time is not an article timestamp.",
        "items": feed_items_to_dicts(items),
        "source_errors": errors,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(items), len(errors)


def run_manual_daily(args: argparse.Namespace) -> None:
    if not args.brief:
        raise ValueError("--brief is required with --run-daily")
    if not args.approve_dr_wolf_reference:
        raise PermissionError("Pass --approve-dr-wolf-reference only after approving the brand reference")
    brief = load_content_brief(args.brief)
    api_key = os.getenv("OPENAI_API_KEY")
    writer = OpenAIContentWriter(api_key, model=os.getenv("OPENAI_MODEL", "gpt-6.2-astra"))
    image_generator = OpenAIImageGenerator(
        api_key, model=os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2.5-sunburst")
    )
    reference = os.getenv("DR_WOLF_REFERENCE_PATH", "brand/dr_wolf_reference.jpg")
    font_paths = {
        "tanglish": os.getenv("FONT_TANGLISH_PATH"),
        "english": os.getenv("FONT_ENGLISH_PATH"),
        "hindi": os.getenv("FONT_HINDI_PATH"),
    }
    result = run_daily_pipeline(
        brief,
        writer=writer,
        image_generator=image_generator,
        reference_path=reference,
        brand_directory=ROOT / "brand",
        reference_approved=True,
        output_directory=args.output_directory,
        font_paths=font_paths,
        content_history_path=ROOT / "data/content_history.json",
        topic_ledger_path=ROOT / "data/topic_ledger.json",
        dashboard_public_directory=ROOT / "frontend/public",
    )
    print(f"Created {result.package.zip_path}")
    print(f"SHA-256: {result.package.sha256}")
    print("Publishing is disabled; review the pack before posting.")


def run_flow_import(args: argparse.Namespace) -> None:
    if not args.brief or not args.draft or not args.flow_image:
        raise ValueError("--brief, --draft and --flow-image are required with --import-flow-export")
    brief = load_content_brief(args.brief)
    draft = load_content_draft(args.draft, brief)
    font_paths = {
        "tanglish": os.getenv("FONT_TANGLISH_PATH"),
        "english": os.getenv("FONT_ENGLISH_PATH"),
        "hindi": os.getenv("FONT_HINDI_PATH"),
    }
    result = package_google_flow_export(
        brief, draft, flow_image_path=args.flow_image,
        output_directory=args.output_directory, font_paths=font_paths,
        content_history_path=ROOT / "data/content_history.json",
        topic_ledger_path=ROOT / "data/topic_ledger.json",
        dashboard_public_directory=ROOT / "frontend/public",
    )
    print(f"Created {result}")
    print("Image source: manually exported Google Flow asset")
    print("Publishing is disabled; review the pack before posting.")

if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(description="VFX FOREX research and content tools")
    parser.add_argument("--fetch-feeds", action="store_true", help="Fetch configured official RSS/Atom feeds")
    parser.add_argument("--run-auto-daily", action="store_true", help="Run the fully automated Gemini daily workflow")
    parser.add_argument("--feed-output", type=Path, default=ROOT / "output/research/latest_feed_items.json")
    parser.add_argument("--run-daily", action="store_true", help="Legacy OpenAI-based manual generation")
    parser.add_argument("--import-flow-export", action="store_true", help="Package a manually exported Google Flow image with reviewed copy")
    parser.add_argument("--draft", type=Path, help="Path to reviewed content draft JSON")
    parser.add_argument("--flow-image", type=Path, help="Path to Google Flow exported image")
    parser.add_argument("--brief", type=Path, help="Path to a human-reviewed JSON content brief")
    parser.add_argument("--approve-dr-wolf-reference", action="store_true", help="Explicitly approve the configured DR.WOLF reference for this run")
    parser.add_argument("--output-directory", type=Path, default=ROOT / "output")
    args = parser.parse_args()
    print(f"Validated {validate_source_registry()} registered sources")
    if args.fetch_feeds:
        count, failures = fetch_feeds(args.feed_output)
        print(f"Fetched {count} unique feed entries; {failures} source errors; wrote {args.feed_output}")
    if args.run_auto_daily:
        run_auto_daily()
    if args.run_daily:
        run_manual_daily(args)
    if args.import_flow_export:
        run_flow_import(args)
    if not args.fetch_feeds and not args.run_daily and not args.import_flow_export and not args.run_auto_daily:
        print("No network requests made. Use --fetch-feeds or --run-daily explicitly.")
