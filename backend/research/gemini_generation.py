"""Gemini API-backed copy and character image generation for scheduled runs."""
from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
from PIL import Image

from .copywriting import ContentBrief, ContentDraft, validate_content_draft

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_IMAGE_BYTES = 30_000_000


def _post(model: str, api_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required; add it once in GitHub Actions secrets.")
    url = f"{API_ROOT}/{model}:generateContent"
    retryable_statuses = {429, 500, 502, 503, 504}
    last_error: Exception | None = None
    with httpx.Client(timeout=httpx.Timeout(180.0, connect=15.0), follow_redirects=False) as client:
        for attempt in range(5):
            try:
                response = client.post(url, params={"key": api_key}, json=payload)
                if response.status_code in retryable_statuses and attempt < 4:
                    retry_after = response.headers.get("Retry-After")
                    try:
                        delay = min(max(float(retry_after), 1.0), 60.0) if retry_after else min(2 ** attempt * 3, 30)
                    except ValueError:
                        delay = min(2 ** attempt * 3, 30)
                    time.sleep(delay)
                    continue
                response.raise_for_status()
                result = response.json()
                break
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= 4:
                    raise RuntimeError(f"Gemini API request failed after 5 attempts: {exc}") from exc
                time.sleep(min(2 ** attempt * 3, 30))
        else:
            if last_error:
                raise RuntimeError(f"Gemini API request failed after 5 attempts: {last_error}") from last_error
            raise RuntimeError("Gemini API request failed after 5 attempts.")
    if not isinstance(result, dict):
        raise ValueError("Gemini API returned an invalid response")
    return result


def _parts(payload: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Gemini returned no candidates")
    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    if not isinstance(parts, list):
        raise ValueError("Gemini response parts are invalid")
    return parts


class GeminiContentWriter:
    def __init__(self, api_key: str, *, model: str = "gemini-3.8-flash"):
        self.api_key = api_key.strip()
        self.model = model

    def generate(self, brief: ContentBrief) -> ContentDraft:
        brief.validate()
        source_payload = {
            "topic": brief.topic,
            "primary_language": brief.primary_language,
            "verified_facts": [
                {"claim_id": f.claim_id, "text": f.text, "source_ids": list(f.source_ids)}
                for f in brief.verified_facts
            ],
            "sources": [
                {"source_id": s.source_id, "publisher": s.publisher, "url": s.url, "published_at": s.published_at}
                for s in brief.source_references
            ],
            "market_interpretation": brief.market_interpretation,
            "reviewed_evergreen": brief.reviewed_evergreen,
        }
        instructions = (
            "You are VFX FOREX's careful editorial writer. Create one useful premium Instagram feed post "
            "and a connected story. Use only supplied facts and sources for current claims. Never invent "
            "prices, dates, statistics, quotes, events, source IDs or URLs. If reviewed_evergreen is true, "
            "write general education only. No buy/sell advice or return promises. Write natural Tanglish "
            "for tanglish, clear English for english and natural Hindi for hindi. Provide all three language "
            "variants. Return only JSON with keys: content_angle, feed_headline, feed_subheadline, feed_points "
            "(1-3), feed_takeaway, interpretation_label, story_headline, story_support, story_takeaway, "
            "story_cta, caption, hashtags (5-15), pinned_comment, poll_question, poll_options (2), "
            "source_ids_used, claim_ids_used, language_variants (tanglish/english/hindi, each with "
            "feed_headline, story_headline, caption)."
        )
        payload = _post(self.model, self.api_key, {
            "contents": [{"role": "user", "parts": [{"text": instructions + "\n\nBRIEF JSON:\n" + json.dumps(source_payload, ensure_ascii=False)}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
        })
        text_parts = [p.get("text", "") for p in _parts(payload) if isinstance(p.get("text"), str)]
        if not text_parts:
            raise ValueError("Gemini copywriter returned no JSON text")
        data = json.loads("\n".join(text_parts))
        if not isinstance(data, dict):
            raise ValueError("Gemini copywriter response must be a JSON object")
        return validate_content_draft(data, brief)


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    image_bytes: bytes
    model: str
    size: str
    request_id: str | None = None


class GeminiImageGenerator:
    def __init__(self, api_key: str, *, model: str = "gemini-3.1-flash-image"):
        self.api_key = api_key.strip()
        self.model = model

    def edit_approved_character_reference(
        self, reference_path: str | Path, prompt: str, *,
        brand_directory: str | Path, reference_approved: bool,
        size: str, quality: str = "high",
    ) -> GeneratedImage:
        if not reference_approved:
            raise PermissionError("The DR.WOLF reference must be approved.")
        reference = Path(reference_path).resolve()
        brand = Path(brand_directory).resolve()
        if not reference.is_relative_to(brand) or not reference.is_file():
            raise PermissionError("DR.WOLF reference must be an existing file inside brand/.")
        raw = reference.read_bytes()
        if len(raw) > 20_000_000:
            raise ValueError("DR.WOLF reference exceeds 20 MB.")
        with Image.open(BytesIO(raw)) as image:
            image.verify()
        suffix = reference.suffix.lower()
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(suffix)
        if not mime:
            raise ValueError("DR.WOLF reference must be JPEG, PNG or WebP.")
        full_prompt = (
            "Use the attached image as the permanent identity reference. Preserve the exact same "
            "South Asian man's face, facial proportions, skin tone, wavy dark hairstyle and full beard. "
            "Do not substitute another person or change his age/ethnicity. Keep a premium black hoodie "
            "with restrained gold VFX FOREX chest branding. Create a fresh premium editorial scene in "
            "a luxury dark trading studio, with realistic skin and hands, restrained gold lighting, "
            "no readable text, no charts with legible numbers, no watermark, no extra people. "
            "Vertical 9:16 portrait; character in upper-middle with clear dark negative space below "
            "for typography. Topic context: " + prompt
        )
        payload = _post(self.model, self.api_key, {
            "contents": [{"role": "user", "parts": [
                {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}},
                {"text": full_prompt},
            ]}],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {"aspectRatio": "9:16", "imageSize": "1K"},
            },
        })
        image_parts = [p["inlineData"] for p in _parts(payload) if isinstance(p.get("inlineData"), dict)]
        if not image_parts or not image_parts[0].get("data"):
            raise ValueError("Gemini image model returned no image; refusing to package a text-only response.")
        image_bytes = base64.b64decode(image_parts[0]["data"], validate=True)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ValueError("Gemini image exceeds 30 MB.")
        with Image.open(BytesIO(image_bytes)) as image:
            image.verify()
        return GeneratedImage(image_bytes=image_bytes, model=self.model, size="9:16 1K")
