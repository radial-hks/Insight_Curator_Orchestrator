#!/usr/bin/env python3
"""Local Triage Engine - Filters articles before evaluation.

Phase 1: Keyword-based filtering
Phase 2: Local LLM triage (coming soon)
"""

import re
from pathlib import Path
from typing import List

from src.collector.fetch_rss import Article


class TriageEngine:
    """Filters articles using keywords or local LLM."""

    def __init__(self):
        """Initialize triage engine."""
        # Load triage prompt from skills/ directory (project root relative)
        project_root = Path(__file__).resolve().parents[2]
        config_path = (
            project_root / "skills" / "triage" / "config" / "triage_prompt.txt"
        )
        with open(config_path) as f:
            self.triage_criteria = f.read()

    def filter_by_keywords(
        self,
        articles: List[Article],
        keywords: List[str],
        mode: str = "include"
    ) -> List[Article]:
        """
        Filter articles by keywords.

        Args:
            articles: List of articles to filter
            keywords: List of keywords to match
            mode: "include" (keep matches) or "exclude" (remove matches)

        Returns:
            Filtered list of articles
        """
        if not keywords:
            return articles

        # Compile regex pattern (escape metacharacters in keywords)
        pattern = re.compile("|".join(re.escape(k) for k in keywords), re.IGNORECASE)

        filtered = []
        for article in articles:
            # Check title and summary
            text = f"{article.title} {article.summary}"
            matches = bool(pattern.search(text))

            if mode == "include" and matches:
                filtered.append(article)
            elif mode == "exclude" and not matches:
                filtered.append(article)

        return filtered

    def filter_with_llm(self, articles: List[Article]) -> List[Article]:
        """
        Filter articles using local LLM.

        Phase 2 implementation - will use omlx.

        Args:
            articles: List of articles to filter

        Returns:
            Filtered list of articles
        """
        # TODO: Implement local LLM triage using omlx
        # Reference: https://github.com/jundot/omlx/releases
        raise NotImplementedError("Local LLM triage coming in Phase 2")


def main():
    """Run triage standalone."""
    from src.collector.fetch_rss import Collector
    from src.state.manager import StateManager

    project_root = Path(__file__).resolve().parents[3]
    state = StateManager(project_root / "memory")
    collector = Collector(state)

    # Fetch articles
    print("Fetching articles...")
    articles = collector.fetch_incremental(batch_size=20)

    print(f"Got {len(articles)} articles")

    # Run triage
    engine = TriageEngine()

    keywords = ["AI", "ML", "LLM", "agent", "Claude", "GPT", "developer"]
    filtered = engine.filter_by_keywords(articles, keywords, mode="include")

    print(f"\nFiltered to {len(filtered)} articles:")

    for i, article in enumerate(filtered[:10], 1):
        print(f"\n{i}. {article.title}")
        print(f"   Source: {article.source}")


if __name__ == "__main__":
    main()
