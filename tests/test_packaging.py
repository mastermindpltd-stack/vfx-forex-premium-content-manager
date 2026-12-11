import zipfile
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from backend.research.copywriting import ContentDraft, SourceReference, VerifiedFact
from backend.research.packaging import DailyPack, package_daily_content


def make_draft():
    return ContentDraft(
        topic="Position sizing basics",
        primary_language="english",
        content_angle="Risk education",
        feed_headline="Size risk before reward",
        feed_subheadline="A clear position sizing guide",
        feed_points=("Know your stop distance", "Set risk before entry"),
        feed_takeaway="Protect capital first",
        interpretation_label="",
        story_headline="Risk first",
        story_support="Plan the loss",
        story_takeaway="Position size matters",
        story_cta="Follow VFX FOREX",
        caption="Learn position sizing. Educational content only.",
        hashtags=("#VFXForex", "#ForexEducation", "#Risk", "#Trading", "#Markets"),
        pinned_comment="What is your risk rule?",
        poll_question="What do you calculate first?",
        poll_options=("Risk", "Reward"),
        source_ids_used=(),
        claim_ids_used=(),
        language_variants={
            "tanglish": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk"},
            "english": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk"},
            "hindi": {"feed_headline": "जोखिम", "story_headline": "जोखिम", "caption": "जोखिम"},
        },
    )


def create_images(folder):
    feed = folder / "feed.png"
    story = folder / "story.png"
    Image.new("RGB", (1080, 1350), (20, 20, 20)).save(feed)
    Image.new("RGB", (1080, 1920), (30, 30, 30)).save(story)
    return feed, story


def test_daily_pack_creates_exact_date_named_zip(tmp_path):
    feed, story = create_images(tmp_path)
    pack = DailyPack(
        draft=make_draft(), feed_image_path=feed, story_image_path=story,
        sources=(), verified_facts=(), reviewed_evergreen=True,
        content_date=date(2026, 12, 11),
    )
    result = package_daily_content(pack, tmp_path / "output")
    assert result.filename == "VFX_FOREX_2026-12-11.zip"
    with zipfile.ZipFile(result.zip_path) as archive:
        names = set(archive.namelist())
        assert "01_INSTAGRAM_POST/post.png" in names
        assert "02_INSTAGRAM_STORY/story.png" in names
        assert "03_RESEARCH/verified_facts.txt" in names
        assert "01_INSTAGRAM_POST/language_variants.txt" in names
        assert "04_BRAND_ASSETS/" in names


def test_packaging_rejects_recent_duplicate_topic(tmp_path):
    feed, story = create_images(tmp_path)
    pack = DailyPack(
        draft=make_draft(), feed_image_path=feed, story_image_path=story,
        sources=(), verified_facts=(), reviewed_evergreen=True,
        content_date=date(2026, 12, 11),
    )
    history = [{"topic": "Position sizing basics", "published_at": "2026-12-01T10:00:00Z"}]
    with pytest.raises(ValueError, match="duplicate"):
        package_daily_content(pack, tmp_path / "output", topic_history=history)


def test_packaging_rejects_news_facts_without_source_reference(tmp_path):
    feed, story = create_images(tmp_path)
    fact = VerifiedFact("claim1", "A macroeconomic fact", ("missing-source",))
    pack = DailyPack(
        draft=make_draft(), feed_image_path=feed, story_image_path=story,
        sources=(), verified_facts=(fact,), content_date=date(2026, 12, 11),
    )
    with pytest.raises(ValueError, match="source references"):
        package_daily_content(pack, tmp_path / "output")


def test_packaging_rejects_unapproved_brand_assets(tmp_path):
    feed, story = create_images(tmp_path)
    brand = tmp_path / "brand"
    brand.mkdir()
    asset = brand / "logo.png"
    asset.write_bytes(b"approved only after user approval")
    pack = DailyPack(
        draft=make_draft(), feed_image_path=feed, story_image_path=story,
        sources=(), verified_facts=(), reviewed_evergreen=True,
        approved_brand_assets=(asset,), brand_directory=brand,
        brand_assets_approved=False, content_date=date(2026, 12, 11),
    )
    with pytest.raises(PermissionError, match="explicit approval"):
        package_daily_content(pack, tmp_path / "output")


def test_packaging_never_overwrites_existing_daily_zip(tmp_path):
    feed, story = create_images(tmp_path)
    pack = DailyPack(
        draft=make_draft(), feed_image_path=feed, story_image_path=story,
        sources=(), verified_facts=(), reviewed_evergreen=True,
        content_date=date(2026, 12, 11),
    )
    output = tmp_path / "output"
    package_daily_content(pack, output)
    with pytest.raises(FileExistsError):
        package_daily_content(pack, output)
