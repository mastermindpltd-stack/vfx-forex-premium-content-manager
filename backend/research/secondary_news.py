"""Secondary market-news discovery clients.

These providers are discovery layers, not authorities for economic data. The returned
records retain original publisher, original URL and publisher publication timestamp.
No article body is downloaded or republished by this module.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from .models import parse_timestamp, validate_http_url
from .normalize import normalize_topic

FINNHUB_NEWS_URL = "https://finnhub.io/api/v1/news"
NEWSAPI_EVERYTHING_URL = "https://newsapi.org/v2/everything"
MAX_NEWS_RESPONSE_BYTES = 3_000_000


@dataclass(frozen=True, slots=True)
class NewsLead:
    lead_id: str
    fingerprint: str
    discovery_provider: str
    publisher: str
    headline: str
    original_url: str
    published_at: str
    category: str | None = None


def _checked_json(response: httpx.Response) -> Any:
    response.raise_for_status()
    if len(response.content) > MAX_NEWS_RESPONSE_BYTES:
        raise ValueError("News API response exceeds the 3 MB safety limit")
    return response.json()


def _make_lead(
    *, provider: str, publisher: str, headline: str, url: str,
    published_at: datetime, category: str | None = None,
) -> NewsLead:
    validate_http_url(url)
    title = headline.strip()
    if not title or not publisher.strip():
        raise ValueError("News lead requires a headline and original publisher")
    normalized = normalize_topic(title)
    if not normalized:
        raise ValueError("News lead headline is empty after normalization")
    fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    item_id = hashlib.sha256(f"{provider}|{publisher.casefold()}|{url}".encode("utf-8")).hexdigest()
    published = parse_timestamp(published_at)
    return NewsLead(
        lead_id=item_id,
        fingerprint=fingerprint,
        discovery_provider=provider,
        publisher=publisher.strip(),
        headline=title,
        original_url=url,
        published_at=published.isoformat().replace("+00:00", "Z"),
        category=category,
    )


class FinnhubNewsClient:
    def __init__(self, api_key: str | None, *, client: httpx.Client | None = None):
        self.api_key = (api_key or "").strip()
        self.client = client

    def fetch_market_news(self, category: str = "forex", *, min_id: int | None = None) -> list[NewsLead]:
        if not self.api_key:
            raise RuntimeError("FINNHUB_API_KEY is required")
        if category not in {"general", "forex", "crypto", "merger"}:
            raise ValueError("Unsupported Finnhub news category")
        params: dict[str, Any] = {"category": category}
        if min_id is not None:
            if min_id < 0:
                raise ValueError("min_id must be non-negative")
            params["minId"] = min_id
        own = self.client is None
        client = self.client or httpx.Client(
            timeout=httpx.Timeout(20.0, connect=5.0),
            follow_redirects=False,
            headers={"X-Finnhub-Token": self.api_key, "Accept": "application/json"},
        )
        try:
            response = client.get(FINNHUB_NEWS_URL, params=params, headers={"X-Finnhub-Token": self.api_key, "Accept": "application/json"})
            payload = _checked_json(response)
        finally:
            if own:
                client.close()
        if not isinstance(payload, list):
            raise ValueError("Finnhub market news response must be a list")
        leads: list[NewsLead] = []
        for item in payload:
            try:
                raw_timestamp = int(item["datetime"])
                if raw_timestamp <= 0:
                    continue
                timestamp = datetime.fromtimestamp(raw_timestamp, tz=UTC)
                leads.append(_make_lead(
                    provider="finnhub",
                    publisher=str(item.get("source", "")),
                    headline=str(item.get("headline", "")),
                    url=str(item.get("url", "")),
                    published_at=timestamp,
                    category=str(item.get("category") or category),
                ))
            except (KeyError, TypeError, ValueError, OverflowError, OSError):
                continue
        return deduplicate_news_leads(leads)


class NewsApiClient:
    def __init__(self, api_key: str | None, *, client: httpx.Client | None = None):
        self.api_key = (api_key or "").strip()
        self.client = client

    def search(
        self, query: str, *, from_date: str | None = None, to_date: str | None = None,
        page_size: int = 50, language: str = "en",
    ) -> list[NewsLead]:
        if not self.api_key:
            raise RuntimeError("NEWS_API_KEY is required")
        if not query.strip() or len(query) > 500:
            raise ValueError("NewsAPI query must contain 1–500 characters")
        if not 1 <= page_size <= 100:
            raise ValueError("NewsAPI page_size must be between 1 and 100")
        params: dict[str, Any] = {
            "q": query,
            "pageSize": page_size,
            "language": language,
            "sortBy": "publishedAt",
        }
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date
        own = self.client is None
        client = self.client or httpx.Client(
            timeout=httpx.Timeout(20.0, connect=5.0),
            follow_redirects=False,
            headers={"X-Api-Key": self.api_key, "Accept": "application/json"},
        )
        try:
            response = client.get(NEWSAPI_EVERYTHING_URL, params=params, headers={"X-Api-Key": self.api_key, "Accept": "application/json"})
            payload = _checked_json(response)
        finally:
            if own:
                client.close()
        if not isinstance(payload, dict):
            raise ValueError("NewsAPI response must be a JSON object")
        if payload.get("status") != "ok":
            raise ValueError(f"NewsAPI request failed: {payload.get('message', payload.get('code'))}")
        articles = payload.get("articles")
        if not isinstance(articles, list):
            raise ValueError("NewsAPI response did not contain an articles list")
        leads: list[NewsLead] = []
        for article in articles:
            source = article.get("source") or {}
            try:
                leads.append(_make_lead(
                    provider="newsapi",
                    publisher=str(source.get("name", "")),
                    headline=str(article.get("title", "")),
                    url=str(article.get("url", "")),
                    published_at=parse_timestamp(str(article["publishedAt"])),
                    category="search",
                ))
            except (KeyError, TypeError, ValueError):
                continue
        return deduplicate_news_leads(leads)


def deduplicate_news_leads(leads: list[NewsLead]) -> list[NewsLead]:
    """Suppress matching headlines across discovery providers; never count them twice."""
    unique: dict[str, NewsLead] = {}
    for lead in leads:
        current = unique.get(lead.fingerprint)
        if current is None or lead.published_at > current.published_at:
            unique[lead.fingerprint] = lead
    return sorted(unique.values(), key=lambda lead: lead.published_at, reverse=True)


def news_leads_to_dicts(leads: list[NewsLead]) -> list[dict[str, Any]]:
    return [asdict(lead) for lead in leads]
