import json
from datetime import date
from types import SimpleNamespace

import pytest
from PIL import Image
from io import BytesIO

from backend.research.copywriting import ContentBrief, ContentDraft
from backend.research.pipeline import run_daily_pipeline, load_history_items


def draft():
    return ContentDraft(
        topic="How stop-loss distance affects position sizing",
        primary_language="english",
        content_angle="Risk education",
        feed_headline="Size risk before reward",
        feed_subheadline="Understand your stop distance",
        feed_points=("Know the stop distance",),
        feed_takeaway="Set risk before entry",
        interpretation_label="",
        story_headline="Risk first",
        story_support="Plan each trade",
        story_takeaway="Protect capital",
        story_cta="Follow VFX FOREX",
        caption="Learn position sizing. Educational only.",
        hashtags=("#VFXForex", "#ForexEducation", "#Risk", "#Trading", "#Markets"),
        pinned_comment="What is your risk rule?",
        poll_question="What comes first?",
        poll_options=("Risk", "Reward"),
        source_ids_used=(),
        claim_ids_used=(),
        language_variants={
            "tanglish": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk"},
            "english": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk"},
            "hindi": {"feed_headline": "जोखिम", "story_headline": "जोखिम", "caption": "जोखिम"},
        },
    )


class FakeWriter:
    def generate(self, brief):
        return draft()


class FakeImageGenerator:
    def edit_approved_character_reference(self, *args, **kwargs):
        image = Image.new("RGB", (1088, 1936), (22, 24, 28))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return SimpleNamespace(image_bytes=buffer.getvalue())


def test_pipeline_creates_zip_and_persists_history_after_success(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    reference = brand / "reference.png"
    Image.new("RGB", (100, 100)).save(reference)
    history = tmp_path / "content_history.json"
    ledger = tmp_path / "topic_ledger.json"
    history.write_text('{"version": 1, "items": []}', encoding="utf-8")
    ledger.write_text('{"version": 1, "items": [], "policy": {"lookback_days": 45}}', encoding="utf-8")

    result = run_daily_pipeline(
        ContentBrief(
            "How stop-loss distance affects position sizing",
            "english", (), (), reviewed_evergreen=True
        ),
        writer=FakeWriter(),
        image_generator=FakeImageGenerator(),
        reference_path=reference,
        brand_directory=brand,
        reference_approved=True,
        output_directory=tmp_path / "output",
        font_paths={"english": None},
        content_date=date(2026, 12, 11),
        content_history_path=history,
        topic_ledger_path=ledger,
        dashboard_public_directory=tmp_path / "frontend" / "public",
    )
    assert result.package.filename == "VFX_FOREX_2026-12-11.zip"
    assert load_history_items(history)[0]["status"] == "generated"
    assert json.loads(ledger.read_text(encoding="utf-8"))["items"][0]["topic_cluster"]
    dashboard = json.loads((tmp_path / "frontend/public/data/dashboard.json").read_text(encoding="utf-8"))
    assert dashboard["latest_pack"]["zip_filename"] == result.package.filename
    assert (tmp_path / "frontend/public/downloads" / result.package.filename).is_file()
    assert (tmp_path / "frontend/public/previews/2026-12-11/post.png").is_file()


def test_pipeline_fails_closed_without_reference_approval(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    reference = brand / "reference.png"
    Image.new("RGB", (100, 100)).save(reference)
    with pytest.raises(PermissionError, match="explicitly approved"):
        run_daily_pipeline(
            ContentBrief("Forex basics", "english", (), (), reviewed_evergreen=True),
            writer=FakeWriter(),
            image_generator=FakeImageGenerator(),
            reference_path=reference,
            brand_directory=brand,
            reference_approved=False,
            output_directory=tmp_path / "output",
            font_paths={"english": None},
            content_date=date(2026, 12, 11),
        )


def test_pipeline_skips_duplicate_before_generation(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    reference = brand / "reference.png"
    Image.new("RGB", (100, 100)).save(reference)
    with pytest.raises(ValueError, match="duplicate"):
        run_daily_pipeline(
            ContentBrief("Forex basics", "english", (), (), reviewed_evergreen=True),
            writer=FakeWriter(),
            image_generator=FakeImageGenerator(),
            reference_path=reference,
            brand_directory=brand,
            reference_approved=True,
            output_directory=tmp_path / "output",
            font_paths={"english": None},
            content_date=date(2026, 12, 11),
            topic_history=[{"topic": "Forex basics", "created_at": "2026-12-01T00:00:00Z"}],
        )


def test_load_content_brief_preserves_source_claim_links(tmp_path):
    from backend.research.pipeline import load_content_brief

    path = tmp_path / "brief.json"
    path.write_text(json.dumps({
        "topic": "Central bank policy statement",
        "primary_language": "english",
        "verified_facts": [{
            "claim_id": "claim1",
            "text": "The central bank published a statement.",
            "source_ids": ["fed"],
        }],
        "source_references": [{
            "source_id": "fed",
            "publisher": "Federal Reserve",
            "url": "https://www.federalreserve.gov/release",
            "published_at": "2026-12-11T07:00:00Z",
        }],
        "market_interpretation": "No directional forecast.",
        "reviewed_evergreen": False,
    }), encoding="utf-8")
    brief = load_content_brief(path)
    assert brief.verified_facts[0].source_ids == ("fed",)
    assert brief.source_references[0].publisher == "Federal Reserve"


def test_load_content_brief_rejects_unknown_source_id(tmp_path):
    from backend.research.pipeline import load_content_brief

    path = tmp_path / "brief.json"
    path.write_text(json.dumps({
        "topic": "Policy statement",
        "primary_language": "english",
        "verified_facts": [{"claim_id": "c1", "text": "A fact", "source_ids": ["unknown"]}],
        "source_references": [],
        "reviewed_evergreen": False,
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown source"):
        load_content_brief(path)
