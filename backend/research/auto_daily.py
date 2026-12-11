"""Scheduled daily workflow: permitted feed scan + evergreen-safe automatic content pack."""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .feeds import collect_configured_feeds, feed_items_to_dicts
from .gemini_generation import GeminiContentWriter, GeminiImageGenerator
from .copywriting import ContentBrief
from .pipeline import load_history_items, run_daily_pipeline

ROOT = Path(__file__).resolve().parents[2]
TOPICS = [
    "How stop-loss distance affects position sizing",
    "Why risk per trade matters more than lot size",
    "How spread and execution costs affect a Forex trade",
    "The difference between base currency and quote currency",
    "How leverage changes margin requirements",
    "Why a trading plan needs a maximum daily loss",
    "How to calculate reward-to-risk before entering a trade",
    "Why a stop-loss is not a guaranteed execution price",
    "How currency correlation can increase portfolio exposure",
    "Why economic calendars matter to Forex risk planning",
    "The difference between a market order and a limit order",
    "How to build a consistent pre-trade checklist",
    "Why position sizing should follow the stop distance",
    "How slippage can affect a trading result",
    "Why backtesting needs out-of-sample validation",
]


def run_auto_daily() -> Path:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Add GEMINI_API_KEY once in GitHub Settings > Secrets and variables > Actions.")
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    history_path = ROOT / "data/content_history.json"
    history = load_history_items(history_path)
    used = {str(item.get("topic", "")).casefold() for item in history[-45:]}
    offset = now.date().toordinal() % len(TOPICS)
    ordered = TOPICS[offset:] + TOPICS[:offset]
    topic = next((candidate for candidate in ordered if candidate.casefold() not in used), None)
    if topic is None:
        raise RuntimeError("All evergreen topics have appeared in recent history; expand the topic library.")
    
    feeds, errors = collect_configured_feeds(ROOT / "data/source_registry.json")
    output_root = ROOT / "output"
    output_root.mkdir(parents=True, exist_ok=True)
    research_path = output_root / "research" / f"feed_scan_{now.date().isoformat()}.json"
    research_path.parent.mkdir(parents=True, exist_ok=True)
    research_path.write_text(json.dumps({
        "scan_date_ist": now.isoformat(),
        "policy": "Feed headlines are discovery leads only. No current-market claims are published from unverified leads. Today's content is reviewed evergreen education.",
        "items": feed_items_to_dicts(feeds)[:50],
        "source_errors": errors,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    brief = ContentBrief(
        topic=topic,
        primary_language="tanglish",
        verified_facts=(),
        source_references=(),
        market_interpretation="",
        reviewed_evergreen=True,
    )
    fonts = {
        "tanglish": os.getenv("FONT_TANGLISH_PATH", "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf"),
        "english": os.getenv("FONT_ENGLISH_PATH", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
        "hindi": os.getenv("FONT_HINDI_PATH", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
    }
    result = run_daily_pipeline(
        brief,
        writer=GeminiContentWriter(api_key, model=os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")),
        image_generator=GeminiImageGenerator(api_key, model=os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")),
        reference_path=ROOT / "brand/dr_wolf_reference.jpg",
        brand_directory=ROOT / "brand",
        reference_approved=True,
        output_directory=output_root,
        font_paths=fonts,
        content_history_path=history_path,
        topic_ledger_path=ROOT / "data/topic_ledger.json",
        dashboard_public_directory=ROOT / "frontend/public",
    )
    print(f"Created {result.package.zip_path}")
    print(f"Topic: {result.topic}")
    print(f"Gemini feed scan: {len(feeds)} entries; {len(errors)} source errors")
    print("Instagram publishing remains disabled; the daily pack is ready for review.")
    return result.package.zip_path
