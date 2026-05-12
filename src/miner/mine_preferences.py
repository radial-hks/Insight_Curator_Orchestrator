#!/usr/bin/env python3
"""Preference Miner - Extracts user preferences from feedback.

Analyzes multiple days of feedback signals to surface reading patterns,
high-resonance keywords, and topics to avoid.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PreferenceInsights:
    """Aggregated preference insights from feedback analysis."""
    high_resonance_keywords: list[str] = field(default_factory=list)
    preferred_sources: list[str] = field(default_factory=list)
    emerging_topics: list[str] = field(default_factory=list)
    avoid_keywords: list[str] = field(default_factory=list)
    engagement_rate: float = 0.0  # ratio of checked/total articles


class PreferenceMiner:
    """Mines user preferences from feedback signals."""

    def mine(
        self,
        feedback_signals: list,
        scored_sources: Optional[dict[str, str]] = None,
    ) -> PreferenceInsights:
        """
        Analyze feedback signals to extract preference patterns.

        Args:
            feedback_signals: List of FeedbackSignal from scanner
            scored_sources: Optional mapping of article title (lowercase) to
                source domain, from the most recent evaluation buffer

        Returns:
            Aggregated preference insights
        """
        if not feedback_signals:
            return PreferenceInsights()

        all_checked = []
        all_unchecked = []
        all_highlights = []
        all_tags = []

        for signal in feedback_signals:
            all_checked.extend(signal.checked_articles)
            all_unchecked.extend(signal.unchecked_articles)
            all_highlights.extend(signal.highlights)
            all_tags.extend(signal.user_tags)

        # Calculate engagement rate
        total = len(all_checked) + len(all_unchecked)
        engagement_rate = len(all_checked) / total if total > 0 else 0.0

        # Extract keywords from checked articles (valued content)
        high_resonance = self._extract_keywords(all_checked)

        # Extract keywords from unchecked (potential avoid list)
        low_resonance = self._extract_keywords(all_unchecked)

        # Keywords that appear in unchecked but not checked
        avoid_set = set(low_resonance) - set(high_resonance)

        # Tags represent explicit user interest
        emerging_topics = list(set(all_tags))

        # Look up preferred sources from scored articles buffer
        if scored_sources:
            source_counts: Counter = Counter()
            for title in all_checked:
                src = scored_sources.get(title.lower().strip())
                if src:
                    source_counts[src] += 1
            preferred_sources = [s for s, _ in source_counts.most_common(5)]
        else:
            preferred_sources = []

        # Keywords from highlights are highest signal
        highlight_keywords = self._extract_keywords(all_highlights)
        # Merge highlight keywords into high_resonance (deduplicated, prioritized)
        combined_resonance = list(dict.fromkeys(highlight_keywords + high_resonance))

        return PreferenceInsights(
            high_resonance_keywords=combined_resonance[:20],
            preferred_sources=preferred_sources,
            emerging_topics=emerging_topics[:10],
            avoid_keywords=list(avoid_set)[:10],
            engagement_rate=round(engagement_rate, 2),
        )

    def _extract_keywords(self, texts: list[str], top_n: int = 15) -> list[str]:
        """Extract most frequent meaningful words from texts."""
        stopwords = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "have", "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "may", "might", "can", "shall", "must",
            "and", "or", "but", "if", "then", "else", "when", "while",
            "of", "at", "by", "for", "with", "about", "between", "through",
            "to", "from", "in", "on", "up", "out", "into", "over",
            "it", "its", "this", "that", "these", "those", "not", "no",
            "so", "too", "very", "just", "also", "more", "most", "some",
            "new", "how", "what", "where", "who", "which", "why",
            "的", "了", "是", "在", "和", "与", "及", "或",
        }

        word_counts: Counter = Counter()
        for text in texts:
            words = re.findall(r"[\w\u4e00-\u9fff]+", text.lower())
            for w in words:
                if len(w) > 2 and w not in stopwords and not w.isdigit():
                    word_counts[w] += 1

        return [word for word, _ in word_counts.most_common(top_n)]

    def generate_criteria_update(self, insights: PreferenceInsights) -> str:
        """
        Generate updated scoring criteria based on preference insights.

        Args:
            insights: PreferenceInsights from mine()

        Returns:
            Updated criteria prompt
        """
        sections = ["Updated scoring criteria based on user preferences:\n"]

        if insights.high_resonance_keywords:
            sections.append(
                f"High Priority Topics:\n{', '.join(insights.high_resonance_keywords)}"
            )

        if insights.preferred_sources:
            sections.append(
                f"Preferred Sources:\n{', '.join(insights.preferred_sources)}"
            )

        if insights.emerging_topics:
            sections.append(
                f"Emerging Interests:\n{', '.join(insights.emerging_topics)}"
            )

        if insights.avoid_keywords:
            sections.append(
                f"Avoid:\n{', '.join(insights.avoid_keywords)}"
            )

        sections.append(f"Engagement Rate: {insights.engagement_rate}")

        return "\n\n".join(sections)

    def to_dict(self, insights: PreferenceInsights) -> dict:
        """Convert insights to dict for pipeline integration."""
        return {
            "high_resonance_keywords": insights.high_resonance_keywords,
            "preferred_sources": insights.preferred_sources,
            "emerging_topics": insights.emerging_topics,
            "avoid_keywords": insights.avoid_keywords,
            "engagement_rate": insights.engagement_rate,
        }


def main():
    """Run miner standalone with mock FeedbackSignals."""
    from dataclasses import dataclass as _dataclass

    @_dataclass
    class _MockFeedbackSignal:
        date: str
        checked_articles: list[str]
        unchecked_articles: list[str]
        highlights: list[str]
        user_tags: list[str]
        was_edited: bool

    mock_signals = [
        _MockFeedbackSignal(
            date="2025-01-15",
            checked_articles=[
                "Agentic AI workflows reshape enterprise automation",
                "Claude 3.5 Sonnet beats GPT-4 on coding benchmarks",
            ],
            unchecked_articles=[
                "Celebrity gossip roundup for January",
                "Stock market daily recap",
            ],
            highlights=["agentic AI", "tool-use paradigm"],
            user_tags=["AI-agents", "LLM"],
            was_edited=True,
        ),
        _MockFeedbackSignal(
            date="2025-01-16",
            checked_articles=[
                "MCP protocol enables universal tool integration",
                "Anthropic releases new agentic coding features",
            ],
            unchecked_articles=[
                "Weather forecast for next week",
            ],
            highlights=["model context protocol"],
            user_tags=["MCP", "AI-agents"],
            was_edited=False,
        ),
    ]

    miner = PreferenceMiner()
    insights = miner.mine(mock_signals)
    criteria = miner.generate_criteria_update(insights)

    print("Mined preferences:")
    print(miner.to_dict(insights))
    print(f"\nEngagement rate: {insights.engagement_rate}")
    print(f"\nSuggested criteria update:\n{criteria}")


if __name__ == "__main__":
    main()
