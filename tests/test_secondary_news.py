import httpx
import pytest

from backend.research.secondary_news import FinnhubNewsClient, NewsApiClient, deduplicate_news_leads


def test_finnhub_news_uses_header_auth_and_converts_unix_timestamp():
    def handler(request):
        assert request.headers["X-Finnhub-Token"] == "secret"
        assert request.url.params["category"] == "forex"
        return httpx.Response(200, json=[{
            "id": 42,
            "datetime": 1796972400,
            "source": "Reuters",
            "headline": "Dollar rises after policy statement",
            "url": "https://www.reuters.com/markets/example",
            "category": "forex",
        }])

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        leads = FinnhubNewsClient("secret", client=client).fetch_market_news()
        assert len(leads) == 1
        assert leads[0].publisher == "Reuters"
        assert leads[0].published_at.endswith("Z")
        assert leads[0].original_url.startswith("https://www.reuters.com/")
    finally:
        client.close()


def test_newsapi_search_uses_header_auth_and_preserves_utc_timestamp():
    def handler(request):
        assert request.headers["X-Api-Key"] == "secret"
        assert request.url.params["q"] == "forex OR central bank"
        return httpx.Response(200, json={"status": "ok", "articles": [{
            "source": {"name": "Financial Times"},
            "title": "Central bank signals policy change",
            "url": "https://www.ft.com/content/example",
            "publishedAt": "2026-12-11T10:00:00Z",
        }]})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        leads = NewsApiClient("secret", client=client).search("forex OR central bank")
        assert len(leads) == 1
        assert leads[0].publisher == "Financial Times"
        assert leads[0].published_at == "2026-12-11T10:00:00Z"
    finally:
        client.close()


def test_news_clients_require_credentials():
    with pytest.raises(RuntimeError, match="FINNHUB_API_KEY"):
        FinnhubNewsClient(None).fetch_market_news()
    with pytest.raises(RuntimeError, match="NEWS_API_KEY"):
        NewsApiClient(None).search("forex")


def test_newsapi_validates_query_and_page_size():
    client = NewsApiClient("secret")
    with pytest.raises(ValueError):
        client.search("")
    with pytest.raises(ValueError):
        client.search("forex", page_size=101)


def test_news_leads_with_same_headline_are_deduplicated_across_providers():
    def handler(request):
        return httpx.Response(200, json=[{
            "datetime": 1796972400, "source": "Reuters",
            "headline": "Central bank announces policy decision",
            "url": "https://www.reuters.com/markets/policy",
        }])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        finnhub = FinnhubNewsClient("secret", client=client).fetch_market_news()
    finally:
        client.close()

    newsapi_lead = finnhub[0]
    from dataclasses import replace
    other_provider = replace(newsapi_lead, discovery_provider="newsapi", lead_id="different")
    assert len(deduplicate_news_leads([newsapi_lead, other_provider])) == 1


def test_invalid_publisher_article_timestamp_is_skipped():
    def handler(request):
        return httpx.Response(200, json=[{
            "datetime": 0, "source": "Unknown",
            "headline": "No timestamp", "url": "https://example.com/a",
        }])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        assert FinnhubNewsClient("secret", client=client).fetch_market_news() == []
    finally:
        client.close()
