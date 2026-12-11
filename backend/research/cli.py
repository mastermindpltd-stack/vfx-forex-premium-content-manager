"""Small local validation entry point; this does not fetch or publish content."""
from __future__ import annotations

import json
from pathlib import Path

from .models import Evidence, ResearchClaim, SourceTier, verify_claim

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


if __name__ == "__main__":
    print(f"Validated {validate_source_registry()} registered sources")
    print("Research engine primitives loaded; no network fetch or publishing performed.")
