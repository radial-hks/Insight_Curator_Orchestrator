"""Shared test fixtures for Insight Curator tests."""

import pytest

from skills.collector.scripts.fetch_rss import Article
from skills.scanner.scripts.scan_feedback import FeedbackSignal


def make_article(
    title="Test Article",
    summary="Test summary",
    id="1",
    url="https://example.com",
    source="test",
    domain="example.com",
    timestamp=0,
):
    """Create an Article with sensible defaults."""
    return Article(
        id=id,
        title=title,
        url=url,
        summary=summary,
        timestamp=timestamp,
        source=source,
        domain=domain,
    )


def make_signal(
    date="2026-01-01",
    checked=None,
    unchecked=None,
    highlights=None,
    tags=None,
    edited=False,
):
    """Create a FeedbackSignal with sensible defaults."""
    return FeedbackSignal(
        date=date,
        checked_articles=checked or [],
        unchecked_articles=unchecked or [],
        highlights=highlights or [],
        user_tags=tags or [],
        was_edited=edited,
    )
