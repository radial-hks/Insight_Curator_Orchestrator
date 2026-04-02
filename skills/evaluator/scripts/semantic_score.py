#!/usr/bin/env python3
"""Semantic Evaluator Script - Scores articles using Claude API.

Can be run standalone or imported as a module.
"""

import asyncio
import sys
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel

# Add parent directories to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "src"))

from models import ClaudeClient
from skills.collector import Article
from state.manager import StateManager


class ArticleScore(BaseModel):
    """Structured output schema for article scoring."""

    resonance_score: int  # 0-100
    novelty_score: int  # 0-100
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
    ):
        """
        Initialize evaluator.

        Args:
            state_manager: State manager for loading criteria
            claude_client: Optional shared Claude client instance
        """
        self.state = state_manager
        self.claude = claude_client or ClaudeClient()

    async def score_batch(
        self, articles: List[Article], max_concurrent: int = 5
    ) -> List[ScoredArticle]:
        """
        Score multiple articles.

        Args:
            articles: List of articles to score
            max_concurrent: Maximum concurrent API calls (not implemented in Phase 1)

        Returns:
            List of scored articles
        """
        # Load current scoring criteria
        criteria = self.state.load_scoring_criteria()

        scored_articles = []

        for article in articles:
            try:
                score = await self._score_single(article, criteria)

                # Calculate total score (weighted average)
                total = int(score.resonance_score * 0.6 + score.novelty_score * 0.4)

                scored_article = ScoredArticle(
                    article=article, score=score, total_score=total
                )

                scored_articles.append(scored_article)

            except Exception as e:
                print(f"Error scoring article '{article.title}': {e}")
                continue

        return scored_articles

    async def _score_single(self, article: Article, criteria: str) -> ArticleScore:
        """
        Score a single article using Claude API.

        Args:
            article: Article to score
            criteria: Scoring criteria prompt

        Returns:
            ArticleScore instance
        """
        # Build prompt
        prompt = f"""Score this article:

Title: {article.title}

Summary: {article.summary[:500]}

Provide scores as JSON with resonance_score, novelty_score, and justification."""

        # Call Claude API with tool use for structured output
        response = self.claude.create_message_with_tools(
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

        # Extract structured output from tool call
        for block in response.content:
            if block.type == "tool_use":
                return ArticleScore(**block.input)

        raise ValueError("No structured output received from Claude")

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

    from skills.collector import Collector

    # Initialize
    state = StateManager()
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
        print(f"   Resonance: {sa.score.resonance_score}, Novelty: {sa.score.novelty_score}")
        print(f"   Justification: {sa.score.justification}")


if __name__ == "__main__":
    asyncio.run(main())
