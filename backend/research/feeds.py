"""Permitted RSS/Atom feed ingestion with strict provenance and safe deduplication.

Only URLs explicitly configured in the repository source registry are fetched.
This module does not crawl publisher websites or infer missing publication times.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import defusedxml.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from defusedxml.common import DefusedXmlException

from .models import SourceTier, parse_timestamp, validate_http_url
from .normalize import normalize_topic

MAX_FEED_BYTES = 2_000_000
MAX_ITEMS_PER_FEED = 100
USER_AGENT = "VFXForexResearchBot/0.1 (+https://github.com/mastermindpltd-stack/vfx-forex-premium-content-manager)"


@dataclass(frozen=True, slots=True)
class FeedItem:
    item_id: str
    fingerprint: str
    source_id: str
    publisher: str
    tier: str
    title: str
    summary: str
    url: str
    published_at: str
    feed_url: str


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, names: set[str]) -> str:
    for child in list(element):
        if _local_name(child.tag) in names:
            return "".join(child.itertext()).strip()
    return ""


def _item_link(element: ET.Element) -> str:
    for child in list(element):
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href")
        rel = child.attrib.get("rel", "alternate")
        if href and rel in {"alternate", ""}:
            return href.strip()
        if child.text and child.text.strip():
            return child.text.strip()
    return ""


def _parse_date(raw: str) -> datetime:
    value = raw.strip()
    try:
        return parse_timestamp(value)
    except (ValueError, TypeError):
        parsed = parsedate_to_datetime(value)
        return parse_timestamp(parsed)


def _clean_summary(value: str) -> str:
    value = html.unescape(value)
    value = re.sub(r"<[^>]*>", " ", value)
    return " ".join(value.split())[:1200]


def parse_feed_xml(
    xml_text: str,
    *,
    source_id: str,
    publisher: str,
    tier: str,
    feed_url: str,
    max_items: int = MAX_ITEMS_PER_FEED,
) -> list[FeedItem]:
    """Parse RSS 2.0 or Atom entries. Entries without dated provenance are skipped."""
    validate_http_url(feed_url)
    SourceTier(tier)
    root = ET.fromstring(xml_text)
    nodes = [node for node in root.iter() if _local_name(node.tag) in {"item", "entry"}]
    results: list[FeedItem] = []
    seen: set[str] = set()

    for node in nodes[:max_items]:
        title = _child_text(node, {"title"})
        link = _item_link(node)
        raw_date = _child_text(node, {"pubdate", "published", "updated", "date"})
        if not title or not link or not raw_date:
            continue
        try:
            published = _parse_date(raw_date)
            validate_http_url(link)
        except (ValueError, TypeError, OverflowError):
            continue

        normalized = normalize_topic(title)
        if not normalized:
            continue
        fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        guid = _child_text(node, {"guid", "id"}) or link
        item_id = hashlib.sha256(f"{source_id}|{guid}".encode("utf-8")).hexdigest()
        summary = _child_text(node, {"description", "summary", "content", "encoded"})
        results.append(FeedItem(
            item_id=item_id,
            fingerprint=fingerprint,
            source_id=source_id,
            publisher=publisher,
            tier=tier,
            title=title.strip(),
            summary=_clean_summary(summary),
            url=link,
            published_at=published.isoformat().replace("+00:00", "Z"),
            feed_url=feed_url,
        ))
    return results


def load_feed_sources(registry_path: str | Path) -> list[dict[str, Any]]:
    registry = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    sources = registry.get("sources", [])
    configured = []
    for source in sources:
        feed_url = source.get("feed_url")
        if not feed_url or source.get("feed_enabled") is not True:
            continue
        validate_http_url(feed_url)
        if urlparse(feed_url).scheme != "https":
            raise ValueError(f"Only HTTPS feeds are allowed: {source.get('id')}")
        allowed_hosts = set(source.get("feed_allowed_hosts", []))
        if urlparse(feed_url).hostname not in allowed_hosts:
            raise ValueError(f"Feed host is not allowlisted for source {source.get('id')}")
        configured.append(source)
    return configured


def fetch_source_feed(
    source: dict[str, Any],
    *,
    client: httpx.Client | None = None,
) -> list[FeedItem]:
    feed_url = str(source["feed_url"])
    validate_http_url(feed_url)
    allowed_hosts = set(source.get("feed_allowed_hosts", []))
    if urlparse(feed_url).hostname not in allowed_hosts:
        raise ValueError("Feed host is not allowlisted")
    own_client = client is None
    active_client = client or httpx.Client(
        timeout=httpx.Timeout(15.0, connect=5.0),
        follow_redirects=False,
        headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
    )
    try:
        with active_client.stream("GET", feed_url) as response:
            if response.is_redirect or 300 <= response.status_code < 400:
                raise ValueError("Feed redirects are disabled; configure the final HTTPS feed URL directly")
            response.raise_for_status()
            final_host = urlparse(str(response.url)).hostname
            if final_host not in allowed_hosts:
                raise ValueError("Feed response host is not allowlisted")
            declared_size = response.headers.get("content-length")
            if declared_size and int(declared_size) > MAX_FEED_BYTES:
                raise ValueError("Feed exceeds the configured 2 MB response limit")
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_FEED_BYTES:
                    raise ValueError("Feed exceeds the configured 2 MB response limit")
                chunks.append(chunk)
            encoding = response.encoding or "utf-8"
            xml_text = b"".join(chunks).decode(encoding)
        return parse_feed_xml(
            xml_text,
            source_id=str(source["id"]),
            publisher=str(source["name"]),
            tier=str(source["tier"]),
            feed_url=feed_url,
        )
    finally:
        if own_client:
            active_client.close()


def collect_configured_feeds(
    registry_path: str | Path,
    *,
    client: httpx.Client | None = None,
) -> tuple[list[FeedItem], list[dict[str, str]]]:
    """Fetch configured feeds independently; preserve per-source failures."""
    items: list[FeedItem] = []
    errors: list[dict[str, str]] = []
    for source in load_feed_sources(registry_path):
        try:
            items.extend(fetch_source_feed(source, client=client))
        except (httpx.HTTPError, ValueError, ET.ParseError, DefusedXmlException, KeyError) as exc:
            errors.append({"source_id": str(source.get("id", "unknown")), "error": str(exc)})
    return deduplicate_feed_items(items), errors


def deduplicate_feed_items(items: list[FeedItem]) -> list[FeedItem]:
    """Keep newest entry per normalized headline; do not count duplicates as corroboration."""
    by_fingerprint: dict[str, FeedItem] = {}
    for item in items:
        existing = by_fingerprint.get(item.fingerprint)
        if existing is None or item.published_at > existing.published_at:
            by_fingerprint[item.fingerprint] = item
    return sorted(by_fingerprint.values(), key=lambda item: item.published_at, reverse=True)


def feed_items_to_dicts(items: list[FeedItem]) -> list[dict[str, Any]]:
    return [asdict(item) for item in items]
