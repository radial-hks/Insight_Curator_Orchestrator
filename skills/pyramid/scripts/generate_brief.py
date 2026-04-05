#!/usr/bin/env python3
"""Pyramid Brief Generator - Creates structured daily briefs.

Can be run standalone or imported as a module.
"""

import asyncio
from datetime import datetime
from typing import List, Optional

from skills.evaluator.scripts.semantic_score import ScoredArticle
from src.models import ClaudeClient


class PyramidGenerator:
    """Generates pyramid-style daily briefs from scored articles."""

    def __init__(self, claude_client: Optional[ClaudeClient] = None):
        """Initialize generator with Claude client.

        Args:
            claude_client: Optional shared Claude client instance
        """
        self.claude = claude_client or ClaudeClient()

    async def generate(
        self, scored_articles: List[ScoredArticle], include_full_content: bool = False
    ) -> str:
        """
        Generate pyramid brief from scored articles.

        Args:
            scored_articles: List of scored articles (Top 10)
            include_full_content: Whether to include full article content (Phase 2)

        Returns:
            Markdown formatted daily brief
        """
        if not scored_articles:
            return self._empty_brief()

        # Prepare articles text for synthesis
        articles_text = self._format_articles_for_synthesis(
            scored_articles, include_full_content
        )

        # Generate brief using Claude
        n = len(scored_articles)
        date_str = datetime.now().strftime('%Y-%m-%d')
        prompt = f"""Synthesize these {n} articles \
into a pyramid-style daily brief:

{articles_text}

Structure your response EXACTLY as follows:

# Daily Brief - {date_str}

## 🔝 塔尖
- 2-3 key cross-article insights (not per-article summaries)
- What are the most important takeaways?

## 🎯 塔腰
- Group articles by theme/topic into clusters
- For each cluster, give a short descriptive title and focus line
- For each article, include:
  - Title with markdown link: [Title](URL)
  - **Score:** total/100 (Res XX / Nov XX)
  - **Insight:** 1-2 sentence key point

## 📝 塔基
- [ ] Concrete next steps to explore
- [ ] Tools or technologies to investigate
- [ ] Topics to follow up on

IMPORTANT formatting rules:
- ALL output MUST be in Chinese. Translate English source content \
into fluent Chinese. Keep technical terms and proper nouns in their \
original English form inline, e.g. "Agent Harness", "MCP", "RAG", \
"fine-tuning". Article titles: if the original is English, provide \
a Chinese translation followed by the original in parentheses, \
e.g. [三智能体协作架构 (Three-Agent Harness)](URL).
- In 塔基, each action item MUST start with exactly `- [ ] ` \
(dash, space, bracket, space, bracket, space). \
Do NOT bold, italicize, or modify the checkbox syntax in any way.
- Use `---` horizontal rules to separate the three sections.
- Keep it concise, actionable, and focused on insights \
rather than just summarizing."""

        response = await asyncio.to_thread(
            self.claude.create_message,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=4000,
        )

        return response.content[0].text

    def _format_articles_for_synthesis(
        self, scored_articles: List[ScoredArticle], include_content: bool
    ) -> str:
        """
        Format articles for synthesis prompt.

        Args:
            scored_articles: List of scored articles
            include_content: Whether to include full content

        Returns:
            Formatted text
        """
        sections = []

        for i, sa in enumerate(scored_articles, 1):
            article = sa.article
            score = sa.score

            section = f"""## Article {i}: {article.title}

- URL: {article.url}
- Source: {article.source}
- Resonance Score: {score.resonance_score}/100
- Novelty Score: {score.novelty_score}/100
- Total Score: {sa.total_score}/100
- Justification: {score.justification}

Summary: {article.summary}"""

            if include_content and getattr(article, "full_content", None):
                section += f"\n\nFull Content:\n{article.full_content[:3000]}"

            sections.append(section)

        return "\n\n---\n\n".join(sections)

    def _empty_brief(self) -> str:
        """Generate empty brief when no articles qualify."""
        date_str = datetime.now().strftime("%Y-%m-%d")

        return f"""# 📊 Daily Brief - {date_str}

## 🔝 塔尖 (Core Conclusions)

No articles met the quality threshold today.

## 🎯 塔腰 (Thematic Clusters)

No articles to display.

## 📝 塔基 (Action Items)

- [ ] Review scoring criteria if this happens frequently
- [ ] Check RSS feed sources
"""


async def main():
    """Run generator standalone for testing."""
    from dotenv import load_dotenv

    load_dotenv()

    # Mock some scored articles for testing
    from skills.collector import Article
    from skills.evaluator.scripts.semantic_score import ArticleScore, ScoredArticle

    mock_articles = [
        ScoredArticle(
            article=Article(
                id="1",
                title="Claude 3.5 Sonnet Released",
                url="https://anthropic.com/claude",
                summary="New Claude model with improved capabilities",
                timestamp=1234567890,
                source="Anthropic",
                domain="anthropic.com"
            ),
            score=ArticleScore(
                resonance_score=90,
                novelty_score=85,
                justification="Highly relevant to current AI work"
            ),
            total_score=88
        )
    ]

    generator = PyramidGenerator()
    brief = await generator.generate(mock_articles)

    print(brief)


if __name__ == "__main__":
    asyncio.run(main())
