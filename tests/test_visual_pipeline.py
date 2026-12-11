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
