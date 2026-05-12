#!/usr/bin/env python3
"""RSS Collector Script - Fetches articles from FreshRSS.

Can be run standalone or imported as a module.
"""

import hashlib
import html
import json
import logging
import os
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from src.state.manager import StateManager

logger = logging.getLogger("insight_curator")


@dataclass
class Article:
    """Article data model."""

    id: str
    title: str
    url: str
    summary: str
    timestamp: int
    source: str
    domain: str
    full_content: Optional[str] = None


class Collector:
    """Fetches RSS articles incrementally from FreshRSS."""

    def __init__(self, state_manager: StateManager):
        """
        Initialize collector.

        Args:
            state_manager: State manager for cursor tracking
        """
        self.state = state_manager

        # Load config from skills/ directory (project root relative)
        project_root = Path(__file__).resolve().parents[2]
        config_path = (
            project_root / "skills" / "collector" / "config" / "rss_sources.json"
        )
        with open(config_path) as f:
            self.config = json.load(f)

        # Get FreshRSS configuration from environment
        self.freshrss_url = os.environ.get("INSIGHT_FRESHRSS_URL")
        if not self.freshrss_url:
            raise ValueError("INSIGHT_FRESHRSS_URL environment variable not set")

        # Detect mode: direct RSS URL (contains query params) vs GReader API
        self.direct_mode = "?" in self.freshrss_url

        if not self.direct_mode:
            self.freshrss_user = os.environ.get("INSIGHT_FRESHRSS_USER")
            self.freshrss_token = os.environ.get("INSIGHT_FRESHRSS_TOKEN")
            if not all([self.freshrss_user, self.freshrss_token]):
                raise ValueError(
                    "FreshRSS credentials not configured in environment"
                )

        self.source_labels = self.config.get("supported_domains", {})

    def fetch_incremental(self, batch_size: Optional[int] = None) -> List[Article]:
        """
        Fetch new articles since last cursor.

        Args:
            batch_size: Maximum number of articles to fetch (default from config)

        Returns:
            List of new articles
        """
        if batch_size is None:
            batch_size = self.config.get("batch_size", 50)

        # Get current cursor
        cursor = self.state.get_rss_cursor()

        # Fetch feed
        try:
            if self.direct_mode:
                xml_text = self._fetch_direct(self.freshrss_url)
            else:
                url = f"{self.freshrss_url}/reader/api/0/stream/contents"
                params = {"output": "json", "n": batch_size}
                if cursor != "0":
                    params["ot"] = cursor
                xml_text = self._fetch_feed(url, params)
            articles = self._parse_feed(xml_text)

            # Update cursor if we got articles
            if articles:
                latest_timestamp = max(article.timestamp for article in articles)
                self.state.update_rss_cursor(str(latest_timestamp))

            return articles

        except urllib.error.HTTPError as e:
            logger.error("HTTP error fetching RSS (status %d): %s", e.code, e)
            if e.code in (401, 403):
                raise
            return []
        except urllib.error.URLError as e:
            logger.error("Network error fetching RSS: %s", e)
            return []
        except ET.ParseError as e:
            logger.error("Failed to parse RSS XML: %s", e)
            return []
        except Exception as e:
            logger.error("Unexpected error in RSS collection: %s", e)
            raise

    def _fetch_direct(self, url: str) -> str:
        """Fetch RSS feed from a direct URL (auth params already in query string)."""
        request = urllib.request.Request(
            url, headers={"User-Agent": "InsightCurator/1.0"}
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8", errors="replace")

    def _fetch_feed(self, url: str, params: dict) -> str:
        """
        Fetch RSS feed from URL.

        Args:
            url: Base URL
            params: Query parameters

        Returns:
            RSS XML text
        """
        query = "&".join(f"{k}={v}" for k, v in params.items())
        full_url = f"{url}?{query}"

        request = urllib.request.Request(
            full_url, headers={"User-Agent": "InsightCurator/1.0"}
        )

        import base64

        credentials = f"{self.freshrss_user}:{self.freshrss_token}"
        encoded = base64.b64encode(credentials.encode()).decode()
        request.add_header("Authorization", f"Basic {encoded}")

        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8", errors="replace")

    def _parse_feed(self, xml_text: str) -> List[Article]:
        """
        Parse RSS XML into articles.

        Args:
            xml_text: RSS XML content

        Returns:
            List of parsed articles
        """
        root = ET.fromstring(xml_text)
        articles = []

        for node in root.findall("./channel/item"):
            title = self._clean_text(node.findtext("title", default=""))
            link = self._clean_text(node.findtext("link", default=""))

            if not title or not link:
                continue

            summary = self._clean_text(node.findtext("description", default=""))

            raw_date = node.findtext("pubDate", default="")
            try:
                published = parsedate_to_datetime(raw_date)
                timestamp = int(published.timestamp())
            except Exception:
                timestamp = int(datetime.now().timestamp())

            domain = urlparse(link).netloc.lower().replace("www.", "")

            article_id = hashlib.sha256(link.encode()).hexdigest()[:16]

            article = Article(
                id=article_id,
                title=title,
                url=link,
                summary=summary,
                timestamp=timestamp,
                source=self._source_label(link),
                domain=domain,
            )

            articles.append(article)

        return articles

    def _clean_text(self, raw: str) -> str:
        """
        Clean HTML tags and normalize whitespace.

        Args:
            raw: Raw text with HTML

        Returns:
            Cleaned text
        """
        text = re.sub(r"<[^>]+>", " ", raw or "")
        text = html.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _source_label(self, link: str) -> str:
        """
        Get human-readable source label from URL.

        Args:
            link: Article URL

        Returns:
            Source label
        """
        domain = urlparse(link).netloc.lower()
        domain = domain.replace("www.", "")

        return self.source_labels.get(domain, domain)


def main():
    """Run the collector standalone."""
    from dotenv import load_dotenv

    load_dotenv()

    # Initialize state manager
    project_root = Path(__file__).resolve().parents[2]
    state = StateManager(project_root / "memory")

    # Initialize collector
    collector = Collector(state)

    # Fetch articles
    print("Fetching RSS articles...")
    articles = collector.fetch_incremental()

    print(f"\nFetched {len(articles)} new articles:")

    for i, article in enumerate(articles[:10], 1):
        print(f"\n{i}. {article.title}")
        print(f"   Source: {article.source}")
        print(f"   URL: {article.url}")

    if len(articles) > 10:
        print(f"\n... and {len(articles) - 10} more")


if __name__ == "__main__":
    main()
