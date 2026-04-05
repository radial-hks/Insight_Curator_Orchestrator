"""LLM client factory — select provider via config/env."""

import os
from typing import Optional

from .base import BaseLLMClient


def create_llm_client(
    provider: Optional[str] = None, **kwargs
) -> BaseLLMClient:
    """Create an LLM client based on the configured provider.

    Args:
        provider: "claude" or "openai". Falls back to INSIGHT_LLM_PROVIDER
                  env var, then defaults to "claude".
        **kwargs: Passed through to the client constructor.
    """
    provider = (
        provider or os.environ.get("INSIGHT_LLM_PROVIDER", "claude")
    ).lower()

    if provider == "claude":
        from .claude_client import ClaudeClient
        return ClaudeClient(**kwargs)
    elif provider == "openai":
        from .openai_client import OpenAIClient
        return OpenAIClient(**kwargs)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")
