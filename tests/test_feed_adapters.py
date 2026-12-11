from backend.research.feeds import deduplicate_feed_items, parse_feed_xml


def test_parse_rss_feed_extracts_provenance_and_normalizes_date():
    xml = """<?xml version="1.0"?>
    <rss version="2.0"><channel><item>
      <title>Fed announces policy decision</title>
      <link>https://www.federalreserve.gov/newsevents/pressreleases/test.htm</link>
      <pubDate>Fri, 11 Dec 2026 12:30:00 +0530</pubDate>
      <description><![CDATA[<p>Policy statement summary.</p>]]></description>
      <guid>release-123</guid>
    </item></channel></rss>"""
    items = parse_feed_xml(
        xml, source_id="fed", publisher="Federal Reserve", tier="primary",
        feed_url="https://www.federalreserve.gov/feeds/press_all.xml",
    )
    assert len(items) == 1
    assert items[0].published_at == "2026-12-11T07:00:00Z"
    assert items[0].summary == "Policy statement summary."
    assert items[0].source_id == "fed"


def test_parse_atom_feed_extracts_alternate_link_and_updated_date():
    xml = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom"><entry>
      <title>ECB publishes monetary policy account</title>
      <link rel="alternate" href="https://www.ecb.europa.eu/press/test"/>
      <updated>2026-12-11T08:00:00+01:00</updated>
      <summary>Account of the latest meeting.</summary>
    </entry></feed>"""
    items = parse_feed_xml(
        xml, source_id="ecb", publisher="European Central Bank", tier="primary",
        feed_url="https://www.ecb.europa.eu/rss/press.html",
    )
    assert len(items) == 1
    assert items[0].published_at == "2026-12-11T07:00:00Z"
    assert items[0].url == "https://www.ecb.europa.eu/press/test"


def test_entries_without_publication_time_or_absolute_link_are_skipped():
    xml = """<rss><channel>
      <item><title>No date</title><link>https://example.com/a</link></item>
      <item><title>Bad URL</title><link>/relative</link><pubDate>Fri, 11 Dec 2026 12:30:00 GMT</pubDate></item>
    </channel></rss>"""
    items = parse_feed_xml(
        xml, source_id="x", publisher="X", tier="primary",
        feed_url="https://example.com/feed.xml",
    )
    assert items == []


def test_duplicate_headlines_across_publishers_are_not_counted_twice():
    xml = """<rss><channel><item>
      <title>Central bank releases policy statement</title>
      <link>https://example.com/a</link>
      <pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate>
    </item></channel></rss>"""
    first = parse_feed_xml(xml, source_id="a", publisher="Publisher A", tier="primary",
                           feed_url="https://example.com/a.xml")[0]
    second = parse_feed_xml(xml, source_id="b", publisher="Publisher B", tier="secondary",
                            feed_url="https://example.com/b.xml")[0]
    assert deduplicate_feed_items([first, second]) == [first]


def test_feed_parser_rejects_non_http_feed_url():
    import pytest
    with pytest.raises(ValueError):
        parse_feed_xml("<rss/>", source_id="x", publisher="X", tier="primary",
                       feed_url="file:///etc/passwd")


def test_source_registry_only_enables_explicit_allowlisted_feeds(tmp_path):
    import json
    from backend.research.feeds import load_feed_sources

    registry = {
        "sources": [
            {"id": "good", "name": "Good", "tier": "primary",
             "feed_enabled": True, "feed_url": "https://official.example/feed.xml",
             "feed_allowed_hosts": ["official.example"]},
            {"id": "off", "name": "Off", "tier": "primary",
             "feed_enabled": False, "feed_url": "https://off.example/feed.xml",
             "feed_allowed_hosts": ["off.example"]},
        ]
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    assert [item["id"] for item in load_feed_sources(path)] == ["good"]


def test_source_registry_rejects_unapproved_feed_host(tmp_path):
    import json
    import pytest
    from backend.research.feeds import load_feed_sources

    registry = {"sources": [{
        "id": "bad", "name": "Bad", "tier": "primary", "feed_enabled": True,
        "feed_url": "https://attacker.example/feed.xml",
        "feed_allowed_hosts": ["official.example"],
    }]}
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(ValueError):
        load_feed_sources(path)


def test_fetch_feed_rejects_redirects():
    import httpx
    import pytest
    from backend.research.feeds import fetch_source_feed

    def handler(request):
        return httpx.Response(302, headers={"Location": "https://elsewhere.example/feed.xml"})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    source = {
        "id": "fed", "name": "Federal Reserve", "tier": "primary",
        "feed_url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "feed_allowed_hosts": ["www.federalreserve.gov"],
    }
    try:
        with pytest.raises(ValueError, match="redirects are disabled"):
            fetch_source_feed(source, client=client)
    finally:
        client.close()

def test_xml_entities_are_rejected_by_hardened_parser():
    import pytest
    from defusedxml.common import DefusedXmlException

    xml = """<!DOCTYPE rss [<!ENTITY x "expanded">]><rss><channel>
      <item><title>&x;</title><link>https://example.com</link>
      <pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>"""
    with pytest.raises(DefusedXmlException):
        parse_feed_xml(xml, source_id="x", publisher="X", tier="primary",
                       feed_url="https://example.com/feed.xml")

def test_fetch_source_feed_uses_allowlisted_https_and_parses_response():
    import httpx
    from backend.research.feeds import fetch_source_feed

    xml = b"""<rss><channel><item><title>Official rate announcement</title>
    <link>https://www.federalreserve.gov/release</link>
    <pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"""

    def handler(request):
        return httpx.Response(200, content=xml, headers={"Content-Type": "application/rss+xml"})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    source = {
        "id": "fed", "name": "Federal Reserve", "tier": "primary",
        "feed_url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "feed_allowed_hosts": ["www.federalreserve.gov"],
    }
    try:
        items = fetch_source_feed(source, client=client)
        assert len(items) == 1
        assert items[0].title == "Official rate announcement"
    finally:
        client.close()


def test_fetch_source_feed_rejects_oversized_content_length():
    import httpx
    import pytest
    from backend.research.feeds import MAX_FEED_BYTES, fetch_source_feed

    def handler(request):
        return httpx.Response(200, content=b"<rss/>",
                              headers={"Content-Length": str(MAX_FEED_BYTES + 1)})

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    source = {
        "id": "fed", "name": "Federal Reserve", "tier": "primary",
        "feed_url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "feed_allowed_hosts": ["www.federalreserve.gov"],
    }
    try:
        with pytest.raises(ValueError, match="2 MB"):
            fetch_source_feed(source, client=client)
    finally:
        client.close()
