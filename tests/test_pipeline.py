"""Integration tests for PipelineOrchestrator (src/orchestrator.py)."""

from unittest.mock import AsyncMock, patch

import pytest

from skills.collector.scripts.fetch_rss import Article
from skills.evaluator.scripts.semantic_score import ArticleScore, ScoredArticle


def make_articles(n=5):
    return [
        Article(
            id=str(i),
            title=f"Article {i}",
            url=f"https://example.com/{i}",
            summary=f"Summary {i}",
            timestamp=1000 + i,
            source="test",
            domain="example.com",
        )
        for i in range(n)
    ]


def make_scored_articles(articles):
    return [
        ScoredArticle(
            article=a,
            score=ArticleScore(
                resonance_score=80,
                novelty_score=70,
                justification="test",
            ),
            total_score=76,
        )
        for a in articles
    ]


class TestPipelineOrchestrator:
    @pytest.fixture
    def mock_orchestrator(self, tmp_path):
        """Create orchestrator with all external deps mocked."""
        with (
            patch("src.orchestrator.Collector"),
            patch("src.orchestrator.Evaluator"),
            patch("src.orchestrator.PyramidGenerator"),
            patch("src.orchestrator.ObsidianIO"),
            patch("src.orchestrator.create_llm_client"),
        ):
            from src.orchestrator import PipelineOrchestrator

            orch = PipelineOrchestrator(tmp_path)

            # Configure mocks
            articles = make_articles(5)
            scored = make_scored_articles(articles)

            orch.collector.fetch_incremental.return_value = articles
            orch.evaluator.score_batch = AsyncMock(return_value=scored)
            orch.evaluator.select_top_k.return_value = scored[:3]
            orch.pyramid.generate = AsyncMock(
                return_value="# Daily Brief\n\nTest content"
            )
            orch.obsidian.create_daily_brief.return_value = tmp_path / "brief.md"

            yield orch

    async def test_full_pipeline_success(self, mock_orchestrator):
        run = await mock_orchestrator.run(batch_size=50, top_k=10, min_score=60)
        assert run.status == "completed"
        assert run.articles_collected == 5
        assert "collection" in run.stages_completed
        assert "evaluation" in run.stages_completed
        assert "synthesis" in run.stages_completed

    async def test_pipeline_no_articles(self, mock_orchestrator):
        mock_orchestrator.collector.fetch_incremental.return_value = []
        run = await mock_orchestrator.run()
        assert run.status == "completed"
        assert run.articles_collected == 0

    async def test_pipeline_error_sets_failed(self, mock_orchestrator):
        mock_orchestrator.collector.fetch_incremental.side_effect = (
            Exception("Network error")
        )
        with pytest.raises(Exception, match="Network error"):
            await mock_orchestrator.run()
