#!/usr/bin/env python3
"""Dynamic Prompt Synthesizer - Generates updated scoring prompts.

Synthesizes preference insights into actionable criteria updates.
"""

import asyncio
from typing import Dict, Optional

from src.models import BaseLLMClient, ClaudeClient


class PromptSynthesizer:
    """Synthesizes dynamic scoring prompts from preferences."""

    def __init__(self, claude_client: Optional[BaseLLMClient] = None):
        """Initialize synthesizer.

        Args:
            claude_client: Optional shared LLM client instance
        """
        self.claude = claude_client or ClaudeClient()

    async def synthesize(self, preferences: Dict, current_criteria: str) -> str:
        """
        Synthesize updated scoring prompt.

        Args:
            preferences: Mined preference insights
            current_criteria: Current scoring criteria

        Returns:
            Updated scoring prompt
        """
        prompt = f"""Based on user behavior analysis, update the scoring criteria:

Current Criteria:
{current_criteria}

User Preferences Detected:
- High resonance keywords: {preferences.get('high_resonance_keywords', [])}
- Preferred sources: {preferences.get('preferred_sources', [])}
- Emerging topics: {preferences.get('emerging_topics', [])}
- Topics to avoid: {preferences.get('avoid_keywords', [])}
- Engagement rate: {preferences.get('engagement_rate', 0.0)}

Generate an updated scoring criteria prompt that:
1. Incorporates these preferences naturally
2. Maintains the existing structure
3. Balances exploration vs exploitation
4. Remains concise and actionable
5. Treats emerging topics as growth areas worth exploring
6. Uses engagement rate to calibrate change magnitude (low rate = bigger shifts needed)

Return only the updated criteria text, nothing else."""

        response = await asyncio.to_thread(
            self.claude.create_message,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2000,
        )

        return response.content[0].text


async def main():
    """Run synthesizer standalone."""
    from dotenv import load_dotenv

    load_dotenv()

    synthesizer = PromptSynthesizer()

    mock_preferences = {
        "high_resonance_keywords": ["agentic AI", "Claude API", "developer tools"],
        "preferred_sources": ["Anthropic", "OpenAI"],
        "avoid_keywords": ["marketing", "crypto"]
    }

    current_criteria = "Focus on AI and software engineering topics."

    new_prompt = await synthesizer.synthesize(mock_preferences, current_criteria)

    print("Updated scoring criteria:")
    print(new_prompt)


if __name__ == "__main__":
    asyncio.run(main())
