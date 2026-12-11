"""Local research tools. Network fetching is opt-in; this CLI never publishes content."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .feeds import collect_configured_feeds, feed_items_to_dicts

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
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    return len(items), len(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="VFX FOREX research feed utilities")
    parser.add_argument("--fetch-feeds", action="store_true", help="Fetch explicitly configured official RSS/Atom feeds")
    parser.add_argument("--output", type=Path, default=ROOT / "output/research/latest_feed_items.json")
    args = parser.parse_args()
    print(f"Validated {validate_source_registry()} registered sources")
    if args.fetch_feeds:
        count, failures = fetch_feeds(args.output)
        print(f"Fetched {count} unique feed entries; {failures} source errors; wrote {args.output}")
    else:
        print("No network requests made. Use --fetch-feeds to fetch configured RSS/Atom sources.")
