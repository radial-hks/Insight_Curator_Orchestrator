#!/usr/bin/env python3
"""Semantic Evaluator Script - Scores articles using Claude API.

Can be run standalone or imported as a module.
"""

import asyncio
import logging
from pathlib import Path
from typing import List, Optional

from pydantic import AliasChoices, BaseModel, Field

from src.collector.fetch_rss import Article
from src.models import ClaudeClient
from src.state.manager import StateManager

logger = logging.getLogger("insight_curator")


class ArticleScore(BaseModel):
    """Structured output schema for article scoring."""

    resonance_score: int = Field(
        validation_alias=AliasChoices("resonance_score", "resonance"),
    )  # 0-100
    novelty_score: int = Field(
        validation_alias=AliasChoices("novelty_score", "novelty"),
    )  # 0-100
    justification: str


class ScoredArticle(BaseModel):
    """Article with score attached."""

    article: Article
    score: ArticleScore
    total_score: int


class Evaluator:
    """Evaluates articles semantically using Claude API."""

    def __init__(
        self,
        state_manager: StateManager,
        claude_client: Optional[ClaudeClient] = None,
        source_config: Optional[dict] = None,
    ):
        """
        Initialize evaluator.

        Args:
            state_manager: State manager for loading criteria
            claude_client: Optional shared Claude client instance
            source_config: Optional source bonus/penalty config from keywords.json
        """
        self.state = state_manager
        self.claude = claude_client or ClaudeClient()
        self.source_config = source_config or {}

    async def score_batch(
        self, articles: List[Article], max_concurrent: int = 3
    ) -> List[ScoredArticle]:
        """Score multiple articles concurrently."""
        criteria = self.state.load_scoring_criteria()
        semaphore = asyncio.Semaphore(max_concurrent)

        async def _score_with_semaphore(article: Article) -> Optional[ScoredArticle]:
            async with semaphore:
                try:
                    score = await self._score_single(article, criteria)
                    total = int(
                        score.resonance_score * 0.6
                        + score.novelty_score * 0.4
                    )
                    total = self._apply_source_adjustment(
                        total, article.domain
                    )
                    return ScoredArticle(
                        article=article,
                        score=score,
                        total_score=total,
                    )
                except Exception as e:
                    logger.warning(
                        "Error scoring article '%s': %s",
                        article.title, e,
                    )
                    return None

        results = await asyncio.gather(*[_score_with_semaphore(a) for a in articles])
        return [r for r in results if r is not None]

    async def _score_single(self, article: Article, criteria: str) -> ArticleScore:
        """Score a single article using Claude API."""
        prompt = f"""Score this article:

Title: {article.title}

Summary: {article.summary[:500]}

Provide scores as JSON with resonance_score, novelty_score, and justification."""

        # Run synchronous API call in thread pool for true concurrency
        response = await asyncio.to_thread(
            self.claude.create_message_with_tools,
            messages=[{"role": "user", "content": prompt}],
            tools=[
                {
                    "name": "output_score",
                    "description": "Output the article score",
                    "input_schema": ArticleScore.model_json_schema(),
                }
            ],
            tool_choice={"type": "tool", "name": "output_score"},
            system=criteria,
            max_tokens=500,
        )

        for block in response.content:
            if block.type == "tool_use":
                return ArticleScore(**block.input)

        raise ValueError("No structured output received from Claude")

    def _apply_source_adjustment(self, total: int, domain: str) -> int:
        """Apply source bonus/penalty from config."""
        if not self.source_config:
            return total
        bonus = self.source_config.get("bonus", {}).get(domain, 0)
        penalty = self.source_config.get("penalty", {}).get(domain, 0)
        return max(0, min(100, total + bonus - penalty))

    def select_top_k(
        self, scored_articles: List[ScoredArticle], k: int = 10, min_score: int = 60
    ) -> List[ScoredArticle]:
        """
        Select top K articles by score.

        Args:
            scored_articles: List of scored articles
            k: Maximum number to select
            min_score: Minimum total score threshold

        Returns:
            Top K articles meeting criteria
        """
        # Filter by minimum score
        qualified = [sa for sa in scored_articles if sa.total_score >= min_score]

        # Sort by total score (descending)
        qualified.sort(key=lambda sa: sa.total_score, reverse=True)

        # Return top K
        return qualified[:k]


async def main():
    """Run evaluator standalone."""
    from dotenv import load_dotenv

    load_dotenv()

    from src.collector.fetch_rss import Collector

    # Initialize
    project_root = Path(__file__).resolve().parents[3]
    state = StateManager(project_root / "memory")
    collector = Collector(state)
    evaluator = Evaluator(state)

    # Fetch some articles
    print("Fetching articles...")
    articles = collector.fetch_incremental(batch_size=10)

    print(f"Got {len(articles)} articles, evaluating...")

    # Score them
    scored = await evaluator.score_batch(articles)

    # Select top articles
    top = evaluator.select_top_k(scored, k=5, min_score=60)

    print(f"\nTop {len(top)} articles:")

    for i, sa in enumerate(top, 1):
        print(f"\n{i}. {sa.article.title}")
        print(f"   Total Score: {sa.total_score}/100")
        print(
            f"   Resonance: {sa.score.resonance_score}, "
            f"Novelty: {sa.score.novelty_score}"
        )
        print(f"   Justification: {sa.score.justification}")


if __name__ == "__main__":
    asyncio.run(main())
