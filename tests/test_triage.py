"""Tests for TriageEngine (skills/triage/scripts/local_triage.py)."""

import pytest

from skills.triage.scripts.local_triage import TriageEngine

from .conftest import make_article


class TestFilterByKeywords:
    @pytest.fixture
    def engine(self):
        return TriageEngine()

    def test_include_mode_keeps_matches(self, engine):
        articles = [make_article(title="AI agent framework released")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="include")
        assert len(result) == 1

    def test_include_mode_rejects_non_matches(self, engine):
        articles = [make_article(title="Celebrity gossip roundup")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="include")
        assert len(result) == 0

    def test_exclude_mode_removes_matches(self, engine):
        articles = [make_article(title="AI agent framework released")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="exclude")
        assert len(result) == 0

    def test_exclude_mode_keeps_non_matches(self, engine):
        articles = [make_article(title="Celebrity gossip roundup")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="exclude")
        assert len(result) == 1

    def test_empty_keywords_returns_all(self, engine):
        articles = [make_article(), make_article(title="Second")]
        result = engine.filter_by_keywords(articles, [], mode="include")
        assert len(result) == 2

    def test_empty_articles_returns_empty(self, engine):
        result = engine.filter_by_keywords([], ["AI"], mode="include")
        assert result == []

    def test_case_insensitive_matching(self, engine):
        articles = [make_article(title="ai agents are cool")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="include")
        assert len(result) == 1

    def test_matches_in_title_only(self, engine):
        articles = [make_article(title="AI framework", summary="No keywords")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="include")
        assert len(result) == 1

    def test_matches_in_summary_only(self, engine):
        articles = [make_article(title="New release", summary="AI framework")]
        result = engine.filter_by_keywords(articles, ["AI"], mode="include")
        assert len(result) == 1

    def test_regex_special_chars_escaped(self, engine):
        """Keywords with regex metacharacters should be treated as literals."""
        articles = [make_article(title="C++ programming guide")]
        result = engine.filter_by_keywords(articles, ["C++"], mode="include")
        assert len(result) == 1

    def test_dot_in_keyword_treated_literally(self, engine):
        """node.js should not match 'nodejs' (dot is literal, not wildcard)."""
        articles = [
            make_article(title="node.js tutorial"),
            make_article(title="nodejs tutorial"),
        ]
        result = engine.filter_by_keywords(articles, ["node.js"], mode="include")
        assert len(result) == 1
        assert result[0].title == "node.js tutorial"

    def test_multiple_keywords(self, engine):
        articles = [
            make_article(title="AI framework"),
            make_article(title="ML pipeline"),
            make_article(title="Celebrity news"),
        ]
        result = engine.filter_by_keywords(articles, ["AI", "ML"], mode="include")
        assert len(result) == 2


class TestFilterWithLlm:
    def test_raises_not_implemented(self):
        engine = TriageEngine()
        with pytest.raises(NotImplementedError):
            engine.filter_with_llm([])
