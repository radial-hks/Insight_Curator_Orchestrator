"""Claude API client wrapper with retry logic."""

import logging
import os
import time
from typing import Any, Optional

from anthropic import Anthropic, APIError, RateLimitError

from .base import BaseLLMClient

logger = logging.getLogger("insight_curator")


class ClaudeClient(BaseLLMClient):
    """Shared Claude API client with configuration management."""

    DEFAULT_MODEL = "claude-sonnet-4-20250514"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")

        self.model = model or os.environ.get(
            "INSIGHT_CLAUDE_MODEL", self.DEFAULT_MODEL
        )
        self.client = Anthropic(api_key=self.api_key)
        self.max_retries = max_retries
        self.base_delay = base_delay

    def _call_with_retry(self, func, **kwargs) -> Any:
        """Call API function with exponential backoff on retryable errors."""
        for attempt in range(self.max_retries + 1):
            try:
                return func(**kwargs)
            except RateLimitError:
                if attempt == self.max_retries:
                    raise
                delay = self.base_delay * (2 ** attempt)
                logger.warning(
                    "Rate limited, retrying in %.1fs (attempt %d/%d)",
                    delay, attempt + 1, self.max_retries,
                )
                time.sleep(delay)
            except APIError as e:
                if attempt == self.max_retries or e.status_code < 500:
                    raise
                delay = self.base_delay * (2 ** attempt)
                logger.warning(
                    "API error %d, retrying in %.1fs (attempt %d/%d)",
                    e.status_code, delay, attempt + 1, self.max_retries,
                )
                time.sleep(delay)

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
        return self._call_with_retry(
            self.client.messages.create, **params
        )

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
        return self._call_with_retry(
            self.client.messages.create, **params
        )
