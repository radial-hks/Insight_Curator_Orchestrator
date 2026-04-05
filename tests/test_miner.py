"""Tests for PreferenceMiner (skills/miner/scripts/mine_preferences.py)."""

import pytest

from skills.miner.scripts.mine_preferences import PreferenceInsights, PreferenceMiner

from .conftest import make_signal


class TestMine:
    @pytest.fixture
    def miner(self):
        return PreferenceMiner()

    def test_empty_signals_returns_defaults(self, miner):
        result = miner.mine([])
        assert result.engagement_rate == 0.0
        assert result.high_resonance_keywords == []
        assert result.preferred_sources == []
        assert result.emerging_topics == []
        assert result.avoid_keywords == []

    def test_engagement_rate_calculated(self, miner):
        signals = [
            make_signal(
                checked=["Article A", "Article B"],
                unchecked=["Article C", "Article D"],
            )
        ]
        result = miner.mine(signals)
        assert result.engagement_rate == 0.5

    def test_full_engagement(self, miner):
        signals = [make_signal(checked=["Article A"])]
        result = miner.mine(signals)
        assert result.engagement_rate == 1.0

    def test_zero_engagement(self, miner):
        signals = [make_signal(unchecked=["Article A"])]
        result = miner.mine(signals)
        assert result.engagement_rate == 0.0

    def test_high_resonance_from_checked(self, miner):
        signals = [
            make_signal(
                checked=[
                    "Agentic AI workflows reshape enterprise automation",
                    "Machine learning infrastructure optimization patterns",
                ],
            )
        ]
        result = miner.mine(signals)
        assert len(result.high_resonance_keywords) > 0
        # "agentic" should appear as a keyword from checked articles
        assert any("agentic" in kw for kw in result.high_resonance_keywords)

    def test_avoid_keywords_from_unchecked_only(self, miner):
        signals = [
            make_signal(
                checked=["Python framework released"],
                unchecked=["Celebrity gossip roundup today"],
            )
        ]
        result = miner.mine(signals)
        # "celebrity" and "gossip" appear only in unchecked, not checked
        avoid_lower = [k.lower() for k in result.avoid_keywords]
        assert "celebrity" in avoid_lower or "gossip" in avoid_lower
        # "python" is in checked, should NOT be in avoid
        assert "python" not in avoid_lower

    def test_highlights_prioritized(self, miner):
        signals = [
            make_signal(
                checked=["Some random article with various keywords"],
                highlights=["agentic AI paradigm"],
            )
        ]
        result = miner.mine(signals)
        # Highlight keywords appear first in the list
        if result.high_resonance_keywords:
            assert "agentic" in result.high_resonance_keywords[0:5]

    def test_emerging_topics_from_tags(self, miner):
        signals = [
            make_signal(tags=["AI-agents", "LLM"]),
            make_signal(tags=["AI-agents", "MCP"]),
        ]
        result = miner.mine(signals)
        topics = set(result.emerging_topics)
        assert "AI-agents" in topics
        assert "LLM" in topics
        assert "MCP" in topics

    def test_emerging_topics_deduplicated(self, miner):
        signals = [
            make_signal(tags=["AI", "AI", "AI"]),
        ]
        result = miner.mine(signals)
        assert result.emerging_topics.count("AI") == 1

    def test_max_limits(self, miner):
        # Generate many unique keywords
        checked = [f"unique_keyword_{i} technology" for i in range(50)]
        tags = [f"tag_{i}" for i in range(20)]
        signals = [make_signal(checked=checked, tags=tags)]
        result = miner.mine(signals)
        assert len(result.high_resonance_keywords) <= 20
        assert len(result.emerging_topics) <= 10
        assert len(result.avoid_keywords) <= 10

    def test_preferred_sources_with_scored_sources(self, miner):
        signals = [
            make_signal(
                checked=["Article from TechCrunch", "Another from TechCrunch"],
            )
        ]
        scored_sources = {
            "article from techcrunch": "techcrunch.com",
            "another from techcrunch": "techcrunch.com",
        }
        result = miner.mine(signals, scored_sources=scored_sources)
        assert "techcrunch.com" in result.preferred_sources

    def test_preferred_sources_without_scored_sources(self, miner):
        signals = [make_signal(checked=["Some article"])]
        result = miner.mine(signals)
        assert result.preferred_sources == []

    def test_multi_day_aggregation(self, miner):
        signals = [
            make_signal(date="2026-01-01", checked=["Day one article A"]),
            make_signal(date="2026-01-02", checked=["Day two article B"]),
        ]
        result = miner.mine(signals)
        assert result.engagement_rate == 1.0
        assert len(result.high_resonance_keywords) > 0


class TestExtractKeywords:
    @pytest.fixture
    def miner(self):
        return PreferenceMiner()

    def test_stopwords_filtered(self, miner):
        result = miner._extract_keywords(["the is are was were and or but"])
        assert result == []

    def test_short_words_filtered(self, miner):
        result = miner._extract_keywords(["AI ML is on up"])
        # "AI" and "ML" are only 2 chars -> filtered
        assert result == []

    def test_digits_filtered(self, miner):
        result = miner._extract_keywords(["2024 123 456"])
        assert result == []

    def test_frequency_ordering(self, miner):
        texts = ["python python python java java rust"]
        result = miner._extract_keywords(texts)
        assert result[0] == "python"
        assert result[1] == "java"
        assert result[2] == "rust"

    def test_chinese_stopwords_filtered(self, miner):
        result = miner._extract_keywords(["的 了 是 在 技术创新"])
        # "技术创新" should remain
        assert "技术创新" in result

    def test_empty_input(self, miner):
        assert miner._extract_keywords([]) == []


class TestToDict:
    def test_all_fields_present(self):
        miner = PreferenceMiner()
        insights = PreferenceInsights(
            high_resonance_keywords=["ai"],
            preferred_sources=["example.com"],
            emerging_topics=["agents"],
            avoid_keywords=["crypto"],
            engagement_rate=0.75,
        )
        d = miner.to_dict(insights)
        assert d["high_resonance_keywords"] == ["ai"]
        assert d["preferred_sources"] == ["example.com"]
        assert d["emerging_topics"] == ["agents"]
        assert d["avoid_keywords"] == ["crypto"]
        assert d["engagement_rate"] == 0.75


class TestGenerateCriteriaUpdate:
    def test_includes_all_sections(self):
        miner = PreferenceMiner()
        insights = PreferenceInsights(
            high_resonance_keywords=["ai", "agents"],
            preferred_sources=["techcrunch.com"],
            emerging_topics=["MCP"],
            avoid_keywords=["crypto"],
            engagement_rate=0.8,
        )
        text = miner.generate_criteria_update(insights)
        assert "ai, agents" in text
        assert "techcrunch.com" in text
        assert "MCP" in text
        assert "crypto" in text
        assert "0.8" in text

    def test_empty_insights_minimal_output(self):
        miner = PreferenceMiner()
        insights = PreferenceInsights()
        text = miner.generate_criteria_update(insights)
        assert "Engagement Rate: 0.0" in text
