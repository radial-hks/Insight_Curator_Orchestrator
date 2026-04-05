"""Tests for Evaluator (skills/evaluator/scripts/semantic_score.py)."""

from unittest.mock import MagicMock, patch

import pytest

from skills.collector.scripts.fetch_rss import Article
from skills.evaluator.scripts.semantic_score import (
    ArticleScore,
    Evaluator,
    ScoredArticle,
)


def make_article(title="Test"):
    return Article(
        id="1", title=title, url="https://example.com",
        summary="Test summary", timestamp=0, source="test", domain="example.com",
    )


class TestArticleScore:
    def test_score_fields(self):
        s = ArticleScore(resonance_score=80, novelty_score=70, justification="Good")
        assert s.resonance_score == 80
        assert s.novelty_score == 70


class TestScoredArticle:
    def test_total_score(self):
        sa = ScoredArticle(
            article=make_article(),
            score=ArticleScore(
                resonance_score=80,
                novelty_score=70,
                justification="test",
            ),
            total_score=int(80 * 0.6 + 70 * 0.4),
        )
        assert sa.total_score == 76  # 48 + 28


class TestSelectTopK:
    @pytest.fixture
    def evaluator(self):
        mock_state = MagicMock()
        mock_state.load_scoring_criteria.return_value = "test criteria"
        with patch("skills.evaluator.scripts.semantic_score.ClaudeClient"):
            return Evaluator(mock_state)

    def _make_scored(self, total_score):
        return ScoredArticle(
            article=make_article(),
            score=ArticleScore(
                resonance_score=total_score,
                novelty_score=total_score,
                justification="test",
            ),
            total_score=total_score,
        )

    def test_select_top_k_basic(self, evaluator):
        articles = [self._make_scored(90), self._make_scored(70), self._make_scored(50)]
        top = evaluator.select_top_k(articles, k=2, min_score=60)
        assert len(top) == 2
        assert top[0].total_score == 90
        assert top[1].total_score == 70

    def test_select_top_k_filters_below_min(self, evaluator):
        articles = [self._make_scored(90), self._make_scored(50), self._make_scored(30)]
        top = evaluator.select_top_k(articles, k=10, min_score=60)
        assert len(top) == 1

    def test_select_top_k_empty_input(self, evaluator):
        assert evaluator.select_top_k([], k=5, min_score=60) == []

    def test_select_top_k_all_below_threshold(self, evaluator):
        articles = [self._make_scored(30), self._make_scored(40)]
        assert evaluator.select_top_k(articles, k=5, min_score=60) == []


class TestScoreBatch:
    @pytest.fixture
    def evaluator_with_mock_claude(self):
        mock_state = MagicMock()
        mock_state.load_scoring_criteria.return_value = "test criteria"

        mock_claude = MagicMock()
        mock_block = MagicMock()
        mock_block.type = "tool_use"
        mock_block.input = {
            "resonance_score": 85,
            "novelty_score": 75,
            "justification": "test",
        }
        mock_response = MagicMock()
        mock_response.content = [mock_block]
        mock_claude.create_message_with_tools.return_value = mock_response

        return Evaluator(mock_state, claude_client=mock_claude)

    async def test_score_batch_success(self, evaluator_with_mock_claude):
        articles = [make_article("A1"), make_article("A2")]
        results = await evaluator_with_mock_claude.score_batch(articles)
        assert len(results) == 2
        assert results[0].total_score == int(85 * 0.6 + 75 * 0.4)  # 81

    async def test_score_batch_handles_single_failure(self):
        mock_state = MagicMock()
        mock_state.load_scoring_criteria.return_value = "test"

        mock_claude = MagicMock()
        good_block = MagicMock(
            type="tool_use",
            input={"resonance_score": 80, "novelty_score": 70, "justification": "ok"},
        )
        mock_claude.create_message_with_tools.side_effect = [
            MagicMock(content=[good_block]),
            Exception("API error"),
        ]

        evaluator = Evaluator(mock_state, claude_client=mock_claude)
        results = await evaluator.score_batch([make_article("A1"), make_article("A2")])
        # Second call failed gracefully -> only 1 result
        assert len(results) == 1
