"""Tests for Collector (skills/collector/scripts/fetch_rss.py)."""

from unittest.mock import MagicMock

import pytest

from skills.collector.scripts.fetch_rss import Article, Collector

SAMPLE_RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>Test Feed</title>
<item>
  <title>Test Article One</title>
  <link>https://example.com/article1</link>
  <description>&lt;p&gt;Article &amp; summary
with &lt;b&gt;HTML&lt;/b&gt;&lt;/p&gt;</description>
  <pubDate>Mon, 01 Jan 2024 12:00:00 +0000</pubDate>
</item>
<item>
  <title>Second Article</title>
  <link>https://blog.example.org/post2</link>
  <description>Clean summary text</description>
  <pubDate>Tue, 02 Jan 2024 12:00:00 +0000</pubDate>
</item>
</channel>
</rss>"""

MALFORMED_RSS = """<?xml version="1.0"?>
<rss><channel>
<item><title>No Link</title></item>
<item><link>https://example.com/nodate</link>
<title>No Date</title><description>Desc</description></item>
</channel></rss>"""


class TestArticleDataclass:
    def test_article_fields(self):
        a = Article(
            id="1", title="T", url="https://example.com",
            summary="S", timestamp=0, source="test", domain="example.com",
        )
        assert a.title == "T"
        assert a.domain == "example.com"


class TestCollectorParsing:
    """Test RSS parsing logic without network calls."""

    @pytest.fixture
    def collector(self):
        """Create a Collector with mocked dependencies, bypassing __init__."""
        c = Collector.__new__(Collector)
        c.state = MagicMock()
        c.state.get_rss_cursor.return_value = "0"
        c.freshrss_url = "https://test.freshrss.com"
        c.freshrss_user = "user"
        c.freshrss_token = "token"
        c.source_labels = {"example.com": "Example"}
        c.config = {"batch_size": 50, "supported_domains": {"example.com": "Example"}}
        return c

    def test_parse_valid_feed(self, collector):
        articles = collector._parse_feed(SAMPLE_RSS_XML)
        assert len(articles) == 2
        assert articles[0].title == "Test Article One"
        assert articles[1].title == "Second Article"

    def test_html_cleaning(self, collector):
        articles = collector._parse_feed(SAMPLE_RSS_XML)
        assert "<p>" not in articles[0].summary
        assert "<b>" not in articles[0].summary
        assert "&amp;" not in articles[0].summary
        assert "Article & summary" in articles[0].summary

    def test_domain_extraction(self, collector):
        articles = collector._parse_feed(SAMPLE_RSS_XML)
        assert articles[0].domain == "example.com"
        assert articles[1].domain == "blog.example.org"

    def test_source_label(self, collector):
        articles = collector._parse_feed(SAMPLE_RSS_XML)
        assert articles[0].source == "Example"  # mapped domain
        assert articles[1].source == "blog.example.org"  # unmapped

    def test_malformed_feed_skips_bad_items(self, collector):
        articles = collector._parse_feed(MALFORMED_RSS)
        # First item has no link -> skipped
        assert len(articles) == 1
        assert articles[0].title == "No Date"

    def test_clean_text_strips_html(self, collector):
        assert collector._clean_text("<p>Hello <b>world</b></p>") == "Hello world"
        assert collector._clean_text("&amp; &lt;") == "& <"
        assert collector._clean_text("  lots   of   spaces  ") == "lots of spaces"
        assert collector._clean_text("") == ""
        assert collector._clean_text(None) == ""
