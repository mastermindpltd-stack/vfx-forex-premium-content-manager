"""Pillow composition for exact Instagram dimensions and readable text overlays."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont

from .copywriting import ContentDraft

FEED_SIZE = (1080, 1350)
STORY_SIZE = (1080, 1920)
GOLD = (197, 161, 91)
IVORY = (233, 229, 220)


def crop_to_size(image_bytes: bytes, target_size: tuple[int, int]) -> Image.Image:
    """Center-crop without stretching, then resize to exact platform dimensions."""
    with Image.open(BytesIO(image_bytes)) as source:
        image = source.convert("RGB")
    target_width, target_height = target_size
    if target_width <= 0 or target_height <= 0:
        raise ValueError("Target dimensions must be positive")
    target_ratio = target_width / target_height
    source_ratio = image.width / image.height
    if source_ratio > target_ratio:
        crop_width = round(image.height * target_ratio)
        left = (image.width - crop_width) // 2
        image = image.crop((left, 0, left + crop_width, image.height))
    else:
        crop_height = round(image.width / target_ratio)
        top = (image.height - crop_height) // 2
        image = image.crop((0, top, image.width, top + crop_height))
    return image.resize(target_size, Image.Resampling.LANCZOS)


def _font(path: str | Path | None, size: int) -> ImageFont.ImageFont:
    if path is None:
        return ImageFont.load_default()
    font_path = Path(path)
    if not font_path.is_file():
        raise FileNotFoundError(f"Required brand font not found: {font_path}")
    return ImageFont.truetype(str(font_path), size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _draw_wrapped(
    draw: ImageDraw.ImageDraw, text: str, position: tuple[int, int],
    font: ImageFont.ImageFont, max_width: int, fill: tuple[int, int, int],
    line_gap: int = 12,
) -> int:
    x, y = position
    for line in _wrap(draw, text, font, max_width):
        draw.text((x, y), line, font=font, fill=fill, stroke_width=0)
        y += draw.textbbox((x, y), line, font=font)[3] - draw.textbbox((x, y), line, font=font)[1] + line_gap
    return y


def compose_instagram_asset(
    background_bytes: bytes,
    draft: ContentDraft,
    output_path: str | Path,
    *,
    asset_type: Literal["feed", "story"],
    font_path: str | Path | None,
) -> Path:
    """Overlay editorial typography onto an AI-generated background."""
    target = FEED_SIZE if asset_type == "feed" else STORY_SIZE
    if draft.primary_language in {"tanglish", "hindi"} and font_path is None:
        raise ValueError("A Tamil-capable or Devanagari-capable brand font is required for this language")
    image = crop_to_size(background_bytes, target).convert("RGBA")
    width, height = target

    # Dark lower gradient protects text contrast while retaining the generated scene.
    overlay_strip = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    start_y = int(height * (0.28 if asset_type == "feed" else 0.30))
    for y in range(start_y, height):
        alpha = int(35 + 175 * ((y - start_y) / max(1, height - start_y)))
        overlay_strip.putpixel((0, y), (9, 10, 12, alpha))
    overlay = overlay_strip.resize(target, Image.Resampling.NEAREST)
    image = Image.alpha_composite(image, overlay)
    draw = ImageDraw.Draw(image)

    scale = width / 1080
    small = _font(font_path, round(22 * scale))
    medium = _font(font_path, round(31 * scale))
    large = _font(font_path, round(62 * scale if asset_type == "feed" else 72 * scale))
    margin = round(76 * scale)
    y = round(height * (0.06 if asset_type == "feed" else 0.07))

    draw.text((margin, y), "VFX FOREX", font=medium, fill=GOLD)
    y += round(74 * scale)

    if asset_type == "feed":
        y = _draw_wrapped(draw, draft.feed_headline, (margin, y), large, width - 2 * margin, IVORY, 10)
        y += round(28 * scale)
        y = _draw_wrapped(draw, draft.feed_subheadline, (margin, y), medium, width - 2 * margin, GOLD)
        y += round(32 * scale)
        for point in draft.feed_points:
            y = _draw_wrapped(draw, f"• {point}", (margin, y), small, width - 2 * margin, IVORY, 12)
            y += round(12 * scale)
        y += round(18 * scale)
        y = _draw_wrapped(draw, draft.feed_takeaway, (margin, y), medium, width - 2 * margin, IVORY)
    else:
        y = _draw_wrapped(draw, draft.story_headline, (margin, y), large, width - 2 * margin, IVORY, 12)
        y += round(40 * scale)
        y = _draw_wrapped(draw, draft.story_support, (margin, y), medium, width - 2 * margin, GOLD)
        y += round(42 * scale)
        y = _draw_wrapped(draw, draft.story_takeaway, (margin, y), medium, width - 2 * margin, IVORY)
        y += round(60 * scale)
        y = _draw_wrapped(draw, draft.poll_question, (margin, y), medium, width - 2 * margin, GOLD)
        y += round(32 * scale)
        for option in draft.poll_options:
            y = _draw_wrapped(draw, f"• {option}", (margin, y), small, width - 2 * margin, IVORY, 10)
        y += round(48 * scale)
        _draw_wrapped(draw, draft.story_cta, (margin, y), medium, width - 2 * margin, GOLD)

    if y > height - round(150 * scale):
        raise ValueError("Generated text exceeds the safe layout area; shorten the copy before rendering")

    footer = "EDUCATIONAL CONTENT • NOT FINANCIAL ADVICE"
    footer_font = _font(font_path, round(16 * scale))
    draw.text((margin, height - round(62 * scale)), footer, font=footer_font, fill=IVORY)

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(destination, format="PNG", optimize=True)
    return destination


def validate_instagram_asset(path: str | Path, *, asset_type: Literal["feed", "story"]) -> tuple[int, int]:
    expected = FEED_SIZE if asset_type == "feed" else STORY_SIZE
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != expected:
            raise ValueError(f"{asset_type} asset must be a PNG with dimensions {expected}")
        return image.size
