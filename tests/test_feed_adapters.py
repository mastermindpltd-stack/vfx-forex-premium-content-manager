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
