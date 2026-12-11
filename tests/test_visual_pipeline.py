import base64
from io import BytesIO

import httpx
import pytest
from PIL import Image

from backend.research.image_generation import OpenAIImageGenerator, validate_generation_size
from backend.research.rendering import FEED_SIZE, STORY_SIZE, crop_to_size, validate_instagram_asset


def png_bytes(size=(128, 128)):
    image = Image.new("RGB", size, (20, 30, 40))
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_image_api_size_validation_accepts_instagram_master_canvases():
    assert validate_generation_size("1088x1360") == (1088, 1360)
    assert validate_generation_size("1088x1936") == (1088, 1936)


def test_image_api_rejects_invalid_dimensions():
    with pytest.raises(ValueError, match="multiples of 16"):
        validate_generation_size("1080x1350")


def test_generate_background_uses_images_api_and_returns_valid_png():
    encoded = base64.b64encode(png_bytes((1088, 1360))).decode()

    def handler(request):
        assert request.url.path == "/v1/images/generations"
        assert request.headers["Authorization"] == "Bearer secret"
        assert request.url.scheme == "https"
        return httpx.Response(200, json={"data": [{"b64_json": encoded}]},
                              headers={"x-request-id": "req_test"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        result = OpenAIImageGenerator("secret", client=client).generate_background(
            "Premium dark finance studio background, no text", size="1088x1360"
        )
        assert result.image_bytes.startswith(b"\x89PNG")
        assert result.request_id == "req_test"
    finally:
        client.close()


def test_character_edit_requires_explicit_approval_and_brand_path(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    reference = brand / "reference.png"
    reference.write_bytes(png_bytes())
    generator = OpenAIImageGenerator("secret")
    with pytest.raises(PermissionError, match="explicitly approved"):
        generator.edit_approved_character_reference(
            reference, "Preserve face", brand_directory=brand,
            reference_approved=False, size="1088x1936"
        )
    with pytest.raises(PermissionError, match="inside the approved brand"):
        generator.edit_approved_character_reference(
            tmp_path / "outside.png", "Preserve face", brand_directory=brand,
            reference_approved=True, size="1088x1936"
        )


def test_image_generator_requires_api_key():
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAIImageGenerator(None).generate_background("background", size="1088x1360")


def test_crop_to_size_preserves_aspect_and_exact_dimensions():
    source = png_bytes((1088, 1936))
    feed = crop_to_size(source, FEED_SIZE)
    story = crop_to_size(source, STORY_SIZE)
    assert feed.size == FEED_SIZE
    assert story.size == STORY_SIZE


def test_validate_asset_rejects_wrong_dimensions(tmp_path):
    path = tmp_path / "wrong.png"
    path.write_bytes(png_bytes())
    with pytest.raises(ValueError, match="dimensions"):
        validate_instagram_asset(path, asset_type="feed")

def test_approved_character_edit_uses_reference_and_validates_output(tmp_path):
    brand = tmp_path / "brand"
    brand.mkdir()
    reference = brand / "dr_wolf.png"
    reference.write_bytes(png_bytes())
    encoded = base64.b64encode(png_bytes((1088, 1936))).decode()

    def handler(request):
        assert request.url.path == "/v1/images/edits"
        assert request.headers["Authorization"] == "Bearer secret"
        assert b"dr_wolf.png" in request.content
        return httpx.Response(200, json={"data": [{"b64_json": encoded}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        result = OpenAIImageGenerator("secret", client=client).edit_approved_character_reference(
            reference,
            "Preserve the exact face. Change the outfit to a black luxury hoodie.",
            brand_directory=brand,
            reference_approved=True,
            size="1088x1936",
        )
        assert result.size == "1088x1936"
    finally:
        client.close()


def test_compose_feed_asset_creates_exact_platform_dimensions(tmp_path):
    from backend.research.copywriting import ContentDraft
    from backend.research.rendering import compose_instagram_asset

    draft = ContentDraft(
        topic="Forex education",
        primary_language="english",
        content_angle="Risk education",
        feed_headline="Risk comes before reward",
        feed_subheadline="Understand the size of each position",
        feed_points=("Know your stop distance",),
        feed_takeaway="Plan the loss before entering a trade",
        interpretation_label="",
        story_headline="Risk first",
        story_support="Plan each trade",
        story_takeaway="Protect capital",
        story_cta="Follow VFX FOREX",
        caption="Educational content only.",
        hashtags=("#VFXForex", "#ForexEducation", "#Risk", "#Trading", "#Markets"),
        pinned_comment="What do you measure first?",
        poll_question="What comes first?",
        poll_options=("Risk", "Reward"),
        source_ids_used=(),
        claim_ids_used=(),
        language_variants={
            "tanglish": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk first"},
            "english": {"feed_headline": "Risk first", "story_headline": "Risk", "caption": "Risk first"},
            "hindi": {"feed_headline": "जोखिम पहले", "story_headline": "जोखिम", "caption": "जोखिम पहले"},
        },
    )
    output = tmp_path / "post.png"
    compose_instagram_asset(png_bytes((1088, 1360)), draft, output,
                            asset_type="feed", font_path=None)
    assert validate_instagram_asset(output, asset_type="feed") == FEED_SIZE


def test_non_english_render_requires_a_script_capable_font():
    from backend.research.copywriting import ContentDraft
    from backend.research.rendering import compose_instagram_asset

    draft = ContentDraft(
        topic="Forex education", primary_language="hindi", content_angle="Education",
        feed_headline="शीर्षक", feed_subheadline="उपशीर्षक", feed_points=("बिंदु",),
        feed_takeaway="सीख", interpretation_label="", story_headline="शीर्षक",
        story_support="समर्थन", story_takeaway="सीख", story_cta="फॉलो करें",
        caption="कैप्शन", hashtags=("#Forex", "#Markets", "#VFX", "#Trading", "#Learn"),
        pinned_comment="प्रश्न", poll_question="सवाल", poll_options=("हाँ", "नहीं"),
        source_ids_used=(), claim_ids_used=(),
        language_variants={
            "tanglish": {"feed_headline": "x", "story_headline": "x", "caption": "x"},
            "english": {"feed_headline": "x", "story_headline": "x", "caption": "x"},
            "hindi": {"feed_headline": "x", "story_headline": "x", "caption": "x"},
        },
    )
    with pytest.raises(ValueError, match="font is required"):
        compose_instagram_asset(png_bytes((1088, 1360)), draft, "unused.png",
                                asset_type="feed", font_path=None)
