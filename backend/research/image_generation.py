"""OpenAI image generation/edit client with an explicit approved-reference gate."""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
from PIL import Image

IMAGES_GENERATIONS_URL = "https://api.openai.com/v1/images/generations"
IMAGES_EDITS_URL = "https://api.openai.com/v1/images/edits"
DEFAULT_IMAGE_MODEL = "gpt-image-2.5-sunburst"
MAX_REFERENCE_BYTES = 20_000_000
MAX_RESPONSE_BYTES = 30_000_000


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    image_bytes: bytes
    model: str
    size: str
    request_id: str | None


def validate_generation_size(size: str) -> tuple[int, int]:
    try:
        width_text, height_text = size.lower().split("x", maxsplit=1)
        width, height = int(width_text), int(height_text)
    except (ValueError, AttributeError) as exc:
        raise ValueError("Image size must use WIDTHxHEIGHT format") from exc
    pixels = width * height
    ratio = max(width, height) / min(width, height) if min(width, height) else 0
    if width % 16 or height % 16:
        raise ValueError("Image API width and height must be multiples of 16")
    if not 655_360 <= pixels <= 8_294_400 or max(width, height) > 3840 or ratio > 3:
        raise ValueError("Image size is outside the supported GPT Image dimensions")
    return width, height


def _decode_image(payload: dict[str, Any], *, model: str, size: str, request_id: str | None) -> GeneratedImage:
    data = payload.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise ValueError("Image API returned no image data")
    encoded = data[0].get("b64_json")
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Image API response is missing b64_json")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Image API returned invalid base64 image data") from exc
    if len(image_bytes) > MAX_RESPONSE_BYTES:
        raise ValueError("Generated image exceeds the 30 MB safety limit")
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            if image.size != validate_generation_size(size):
                raise ValueError("Generated image dimensions do not match the requested canvas")
            image.verify()
    except Exception as exc:
        raise ValueError("Image API returned an invalid image file") from exc
    return GeneratedImage(image_bytes, model, size, request_id)


class OpenAIImageGenerator:
    def __init__(
        self, api_key: str | None, *, model: str = DEFAULT_IMAGE_MODEL,
        client: httpx.Client | None = None,
    ):
        self.api_key = (api_key or "").strip()
        self.model = model
        self.client = client

    def generate_background(
        self, prompt: str, *, size: str, quality: str = "high",
    ) -> GeneratedImage:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required")
        validate_generation_size(size)
        if not prompt.strip():
            raise ValueError("Image prompt is required")
        if quality not in {"low", "medium", "high", "xhigh", "max", "auto"}:
            raise ValueError("Unsupported image quality")
        own = self.client is None
        client = self.client or httpx.Client(
            timeout=httpx.Timeout(180.0, connect=10.0), follow_redirects=False
        )
        try:
            response = client.post(
                IMAGES_GENERATIONS_URL,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "size": size,
                    "quality": quality,
                    "output_format": "png",
                    "n": 1,
                },
            )
            response.raise_for_status()
            if len(response.content) > MAX_RESPONSE_BYTES:
                raise ValueError("Image API response exceeds the 30 MB safety limit")
            payload = response.json()
            request_id = response.headers.get("x-request-id")
        finally:
            if own:
                client.close()
        return _decode_image(payload, model=self.model, size=size, request_id=request_id)

    def edit_approved_character_reference(
        self,
        reference_path: str | Path,
        prompt: str,
        *,
        brand_directory: str | Path,
        reference_approved: bool,
        size: str,
        quality: str = "high",
    ) -> GeneratedImage:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required")
        if not reference_approved:
            raise PermissionError("The DR.WOLF reference must be explicitly approved before use")
        validate_generation_size(size)
        if not prompt.strip():
            raise ValueError("Image edit prompt is required")
        if quality not in {"low", "medium", "high", "xhigh", "max", "auto"}:
            raise ValueError("Unsupported image quality")
        path = Path(reference_path).resolve()
        brand_root = Path(brand_directory).resolve()
        if not path.is_relative_to(brand_root):
            raise PermissionError("Character reference must be stored inside the approved brand directory")
        if not path.is_file():
            raise FileNotFoundError(f"Character reference not found: {path}")
        if path.stat().st_size > MAX_REFERENCE_BYTES:
            raise ValueError("Character reference exceeds the 20 MB safety limit")
        try:
            with Image.open(path) as reference:
                reference.verify()
        except Exception as exc:
            raise ValueError("Character reference is not a valid image") from exc
        mime_by_suffix = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
        mime = mime_by_suffix.get(path.suffix.lower())
        if mime is None:
            raise ValueError("Character reference must be JPEG, PNG or WebP")
        own = self.client is None
        client = self.client or httpx.Client(
            timeout=httpx.Timeout(180.0, connect=10.0), follow_redirects=False
        )
        try:
            response = client.post(
                IMAGES_EDITS_URL,
                headers={"Authorization": f"Bearer {self.api_key}"},
                data={
                    "model": self.model,
                    "prompt": prompt,
                    "size": size,
                    "quality": quality,
                    "output_format": "png",
                    "n": "1",
                },
                files={"image[]": (path.name, path.read_bytes(), mime)},
            )
            response.raise_for_status()
            if len(response.content) > MAX_RESPONSE_BYTES:
                raise ValueError("Image API response exceeds the 30 MB safety limit")
            payload = response.json()
            request_id = response.headers.get("x-request-id")
        finally:
            if own:
                client.close()
        return _decode_image(payload, model=self.model, size=size, request_id=request_id)
