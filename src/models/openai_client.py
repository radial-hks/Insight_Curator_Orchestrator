"""OpenAI-compatible API client with Anthropic response adapter."""

import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from openai import APIError, OpenAI, RateLimitError

from .base import BaseLLMClient

logger = logging.getLogger("insight_curator")


# ---------------------------------------------------------------------------
# Adapter dataclasses — mimic Anthropic SDK response structure
# ---------------------------------------------------------------------------

@dataclass
class AnthropicTextBlock:
    """Mimics anthropic TextBlock: response.content[].text"""

    text: str
    type: str = "text"


@dataclass
class AnthropicToolUseBlock:
    """Mimics anthropic ToolUseBlock: response.content[].input"""

    name: str
    input: dict
    id: str = ""
    type: str = "tool_use"


@dataclass
class AnthropicStyleResponse:
    """Mimics anthropic Message: response.content[]"""

    content: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Format translation helpers
# ---------------------------------------------------------------------------

def _translate_tools(anthropic_tools: list[dict]) -> list[dict]:
    """Convert Anthropic tool format to OpenAI function-calling format.

    Anthropic: {"name": "X", "description": "Y", "input_schema": {...}}
    OpenAI:    {"type": "function", "function": {"name": "X", ...}}
    """
    openai_tools = []
    for tool in anthropic_tools:
        openai_tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("input_schema", {}),
            },
        })
    return openai_tools


def _translate_tool_choice(
    anthropic_choice: Optional[dict],
) -> Optional[str | dict]:
    """Convert Anthropic tool_choice to OpenAI format.

    {"type": "tool", "name": "X"} → {"type": "function", "function": {"name": "X"}}
    {"type": "auto"}              → "auto"
    {"type": "any"}               → "required"
    """
    if anthropic_choice is None:
        return None
    choice_type = anthropic_choice.get("type", "auto")
    if choice_type == "tool":
        return {
            "type": "function",
            "function": {"name": anthropic_choice["name"]},
        }
    if choice_type == "any":
        return "required"
    return "auto"


def _build_messages(
    messages: list[dict], system: Optional[str]
) -> list[dict]:
    """Prepend system message if provided (OpenAI uses role=system)."""
    if system:
        return [{"role": "system", "content": system}, *messages]
    return messages


def _wrap_response(openai_response: Any) -> AnthropicStyleResponse:
    """Convert OpenAI ChatCompletion to AnthropicStyleResponse."""
    blocks: list = []
    choice = openai_response.choices[0]
    msg = choice.message

    if msg.tool_calls:
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments)
            except (json.JSONDecodeError, TypeError) as e:
                raise ValueError(
                    f"Failed to parse tool call arguments: {e}"
                ) from e
            blocks.append(AnthropicToolUseBlock(
                name=tc.function.name,
                input=args,
                id=tc.id or "",
            ))

    if msg.content:
        blocks.append(AnthropicTextBlock(text=msg.content))

    return AnthropicStyleResponse(content=blocks)


# ---------------------------------------------------------------------------
# OpenAI-compatible client
# ---------------------------------------------------------------------------

class OpenAIClient(BaseLLMClient):
    """LLM client for OpenAI-compatible APIs (OpenAI, Qianfan, Ollama, etc.)."""

    DEFAULT_MODEL = "gpt-4o"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ):
        self.api_key = api_key or os.environ.get("INSIGHT_OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("INSIGHT_OPENAI_API_KEY not set")

        self.model = model or os.environ.get(
            "INSIGHT_OPENAI_MODEL", self.DEFAULT_MODEL
        )
        self.base_url = base_url or os.environ.get("INSIGHT_OPENAI_BASE_URL")
        self.max_retries = max_retries
        self.base_delay = base_delay

        client_kwargs: dict[str, Any] = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
        self.client = OpenAI(**client_kwargs)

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
            "messages": _build_messages(messages, system),
        }
        raw = self._call_with_retry(
            self.client.chat.completions.create, **params
        )
        return _wrap_response(raw)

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
            "messages": _build_messages(messages, system),
            "tools": _translate_tools(tools),
        }
        translated_choice = _translate_tool_choice(tool_choice)
        if translated_choice is not None:
            params["tool_choice"] = translated_choice
        raw = self._call_with_retry(
            self.client.chat.completions.create, **params
        )
        return _wrap_response(raw)
