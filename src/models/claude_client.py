"""Claude API client wrapper."""

import os
from typing import Any, Optional

from anthropic import Anthropic

from .base import BaseLLMClient


class ClaudeClient(BaseLLMClient):
    """Shared Claude API client with configuration management."""

    DEFAULT_MODEL = "claude-sonnet-4-20250514"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")

        self.model = model or os.environ.get("INSIGHT_CLAUDE_MODEL", self.DEFAULT_MODEL)
        self.client = Anthropic(api_key=self.api_key)

    def create_message(
        self,
        messages: list[dict],
        system: Optional[str] = None,
        max_tokens: int = 4096,
        **kwargs,
    ) -> Any:
        params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages,
            **kwargs,
        }
        if system:
            params["system"] = system
        return self.client.messages.create(**params)

    def create_message_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_choice: Optional[dict] = None,
        system: Optional[str] = None,
        max_tokens: int = 4096,
        **kwargs,
    ) -> Any:
        params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages,
            "tools": tools,
            **kwargs,
        }
        if system:
            params["system"] = system
        if tool_choice:
            params["tool_choice"] = tool_choice
        return self.client.messages.create(**params)
