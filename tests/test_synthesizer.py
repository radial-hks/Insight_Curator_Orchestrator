"""Tests for PromptSynthesizer (skills/synthesizer/scripts/synthesize_prompt.py)."""

from unittest.mock import MagicMock, patch

import pytest


class TestPromptSynthesizer:
    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM client that returns predictable text."""
        client = MagicMock()
        mock_block = MagicMock()
        mock_block.text = "Updated scoring criteria text"
        mock_response = MagicMock()
        mock_response.content = [mock_block]
        client.create_message.return_value = mock_response
        return client

    @pytest.fixture
    def full_preferences(self):
        return {
            "high_resonance_keywords": ["agentic AI", "Claude API"],
            "preferred_sources": ["Anthropic", "OpenAI"],
            "emerging_topics": ["MCP", "tool-use"],
            "avoid_keywords": ["crypto", "marketing"],
            "engagement_rate": 0.75,
        }

    async def test_synthesize_returns_llm_output(self, mock_llm, full_preferences):
        from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer

        synth = PromptSynthesizer(claude_client=mock_llm)
        result = await synth.synthesize(full_preferences, "Current criteria text")
        assert result == "Updated scoring criteria text"

    async def test_prompt_contains_all_preference_fields(
        self, mock_llm, full_preferences
    ):
        from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer

        synth = PromptSynthesizer(claude_client=mock_llm)
        await synth.synthesize(full_preferences, "Current criteria")

        # Capture the prompt sent to the LLM
        call_args = mock_llm.create_message.call_args
        prompt_text = call_args[1]["messages"][0]["content"]

        assert "agentic AI" in prompt_text
        assert "Anthropic" in prompt_text
        assert "MCP" in prompt_text
        assert "crypto" in prompt_text
        assert "0.75" in prompt_text

    async def test_prompt_contains_current_criteria(self, mock_llm, full_preferences):
        from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer

        synth = PromptSynthesizer(claude_client=mock_llm)
        await synth.synthesize(full_preferences, "My custom scoring rules here")

        call_args = mock_llm.create_message.call_args
        prompt_text = call_args[1]["messages"][0]["content"]
        assert "My custom scoring rules here" in prompt_text

    async def test_prompt_contains_emerging_topics_guidance(
        self, mock_llm, full_preferences
    ):
        from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer

        synth = PromptSynthesizer(claude_client=mock_llm)
        await synth.synthesize(full_preferences, "criteria")

        call_args = mock_llm.create_message.call_args
        prompt_text = call_args[1]["messages"][0]["content"]
        assert "emerging topics" in prompt_text.lower()
        assert "engagement rate" in prompt_text.lower()

    async def test_default_client_when_none_provided(self):
        with patch(
            "skills.synthesizer.scripts.synthesize_prompt.ClaudeClient"
        ) as MockClaude:
            from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer

            synth = PromptSynthesizer()
            assert synth.claude == MockClaude.return_value
