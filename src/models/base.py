"""Base model client interfaces."""

from abc import ABC, abstractmethod
from typing import Any


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    def create_message(self, **kwargs) -> Any:
        """Create a message/completion."""
        ...

    @abstractmethod
    def create_message_with_tools(self, **kwargs) -> Any:
        """Create a message with tool use."""
        ...
