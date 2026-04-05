"""Tests for OpenAI-compatible client, adapter, and factory."""

import json
from unittest.mock import MagicMock, patch

import pytest

from src.models.factory import create_llm_client
from src.models.openai_client import (
    AnthropicStyleResponse,
    OpenAIClient,
    _build_messages,
    _translate_tool_choice,
    _translate_tools,
    _wrap_response,
)

# ---------------------------------------------------------------------------
# _translate_tools
# ---------------------------------------------------------------------------


class TestTranslateTools:
    def test_single_tool(self):
        anthropic_tools = [
            {
                "name": "output_score",
                "description": "Output the article score",
                "input_schema": {
                    "type": "object",
                    "properties": {"score": {"type": "integer"}},
                },
            }
        ]
        result = _translate_tools(anthropic_tools)
        assert len(result) == 1
        assert result[0]["type"] == "function"
        assert result[0]["function"]["name"] == "output_score"
        assert result[0]["function"]["description"] == "Output the article score"
        assert result[0]["function"]["parameters"] == {
            "type": "object",
            "properties": {"score": {"type": "integer"}},
        }

    def test_empty_tools(self):
        assert _translate_tools([]) == []

    def test_multiple_tools(self):
        tools = [
            {"name": "a", "description": "A", "input_schema": {}},
            {"name": "b", "description": "B", "input_schema": {"type": "object"}},
        ]
        result = _translate_tools(tools)
        assert len(result) == 2
        assert result[0]["function"]["name"] == "a"
        assert result[1]["function"]["name"] == "b"


# ---------------------------------------------------------------------------
# _translate_tool_choice
# ---------------------------------------------------------------------------


class TestTranslateToolChoice:
    def test_none(self):
        assert _translate_tool_choice(None) is None

    def test_specific_tool(self):
        result = _translate_tool_choice({"type": "tool", "name": "output_score"})
        assert result == {
            "type": "function",
            "function": {"name": "output_score"},
        }

    def test_auto(self):
        assert _translate_tool_choice({"type": "auto"}) == "auto"

    def test_any(self):
        assert _translate_tool_choice({"type": "any"}) == "required"


# ---------------------------------------------------------------------------
# _build_messages
# ---------------------------------------------------------------------------


class TestBuildMessages:
    def test_with_system(self):
        msgs = [{"role": "user", "content": "hello"}]
        result = _build_messages(msgs, "You are a scorer.")
        assert len(result) == 2
        assert result[0] == {"role": "system", "content": "You are a scorer."}
        assert result[1] == {"role": "user", "content": "hello"}

    def test_without_system(self):
        msgs = [{"role": "user", "content": "hello"}]
        result = _build_messages(msgs, None)
        assert result is msgs  # same list, not copied

    def test_empty_system(self):
        msgs = [{"role": "user", "content": "hello"}]
        result = _build_messages(msgs, "")
        assert result is msgs  # empty string is falsy


# ---------------------------------------------------------------------------
# _wrap_response
# ---------------------------------------------------------------------------


def _make_openai_response(content=None, tool_calls=None):
    """Build a mock OpenAI ChatCompletion response."""
    msg = MagicMock()
    msg.content = content
    msg.tool_calls = tool_calls

    choice = MagicMock()
    choice.message = msg

    response = MagicMock()
    response.choices = [choice]
    return response


class TestWrapResponse:
    def test_text_response(self):
        resp = _make_openai_response(content="Hello world")
        wrapped = _wrap_response(resp)
        assert isinstance(wrapped, AnthropicStyleResponse)
        assert len(wrapped.content) == 1
        assert wrapped.content[0].type == "text"
        assert wrapped.content[0].text == "Hello world"

    def test_tool_call_response(self):
        tc = MagicMock()
        tc.function.name = "output_score"
        tc.function.arguments = json.dumps({"score": 85, "reason": "good"})
        tc.id = "call_123"

        resp = _make_openai_response(tool_calls=[tc])
        wrapped = _wrap_response(resp)
        assert len(wrapped.content) == 1
        block = wrapped.content[0]
        assert block.type == "tool_use"
        assert block.name == "output_score"
        assert block.input == {"score": 85, "reason": "good"}
        assert block.id == "call_123"

    def test_tool_call_with_text(self):
        """Some models return both text and tool calls."""
        tc = MagicMock()
        tc.function.name = "fn"
        tc.function.arguments = "{}"
        tc.id = "call_1"

        resp = _make_openai_response(content="thinking...", tool_calls=[tc])
        wrapped = _wrap_response(resp)
        # Tool use blocks come first, then text
        assert len(wrapped.content) == 2
        assert wrapped.content[0].type == "tool_use"
        assert wrapped.content[1].type == "text"

    def test_malformed_json_raises(self):
        tc = MagicMock()
        tc.function.name = "fn"
        tc.function.arguments = "not-json"
        tc.id = "call_bad"

        resp = _make_openai_response(tool_calls=[tc])
        with pytest.raises(ValueError, match="Failed to parse"):
            _wrap_response(resp)

    def test_empty_response(self):
        resp = _make_openai_response(content=None, tool_calls=None)
        wrapped = _wrap_response(resp)
        assert wrapped.content == []


# ---------------------------------------------------------------------------
# OpenAIClient
# ---------------------------------------------------------------------------


class TestOpenAIClientCreateMessage:
    @patch("src.models.openai_client.OpenAI")
    def test_basic_call(self, mock_openai_cls):
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        # Set up the mock response
        mock_resp = _make_openai_response(content="Generated brief")
        mock_client.chat.completions.create.return_value = mock_resp

        client = OpenAIClient(api_key="test-key", model="gpt-4o")
        result = client.create_message(
            messages=[{"role": "user", "content": "hi"}],
            system="Be helpful",
            max_tokens=1000,
        )

        # Verify the SDK was called correctly
        call_kwargs = mock_client.chat.completions.create.call_args[1]
        assert call_kwargs["model"] == "gpt-4o"
        assert call_kwargs["max_tokens"] == 1000
        assert call_kwargs["messages"][0] == {
            "role": "system", "content": "Be helpful"
        }
        assert call_kwargs["messages"][1] == {
            "role": "user", "content": "hi"
        }

        # Verify response was wrapped
        assert isinstance(result, AnthropicStyleResponse)
        assert result.content[0].text == "Generated brief"


class TestOpenAIClientCreateMessageWithTools:
    @patch("src.models.openai_client.OpenAI")
    def test_tool_call(self, mock_openai_cls):
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        tc = MagicMock()
        tc.function.name = "output_score"
        tc.function.arguments = json.dumps({"resonance_score": 90})
        tc.id = "call_abc"
        mock_resp = _make_openai_response(tool_calls=[tc])
        mock_client.chat.completions.create.return_value = mock_resp

        client = OpenAIClient(api_key="test-key", model="gpt-4o")
        result = client.create_message_with_tools(
            messages=[{"role": "user", "content": "Score this"}],
            tools=[{
                "name": "output_score",
                "description": "Score",
                "input_schema": {"type": "object"},
            }],
            tool_choice={"type": "tool", "name": "output_score"},
            system="You are a scorer",
        )

        # Verify tools were translated
        call_kwargs = mock_client.chat.completions.create.call_args[1]
        assert call_kwargs["tools"][0]["type"] == "function"
        assert call_kwargs["tools"][0]["function"]["name"] == "output_score"
        assert call_kwargs["tools"][0]["function"]["parameters"] == {
            "type": "object"
        }
        assert call_kwargs["tool_choice"] == {
            "type": "function",
            "function": {"name": "output_score"},
        }

        # Verify response adapter
        assert result.content[0].type == "tool_use"
        assert result.content[0].input == {"resonance_score": 90}


# ---------------------------------------------------------------------------
# Retry logic
# ---------------------------------------------------------------------------


class TestOpenAIClientRetry:
    @patch("src.models.openai_client.time.sleep")
    @patch("src.models.openai_client.OpenAI")
    def test_retry_on_rate_limit(self, mock_openai_cls, mock_sleep):
        from openai import RateLimitError as OpenAIRateLimit

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        mock_resp = _make_openai_response(content="ok")
        # Fail first, succeed second
        mock_err = OpenAIRateLimit(
            message="rate limited",
            response=MagicMock(status_code=429),
            body=None,
        )
        mock_client.chat.completions.create.side_effect = [
            mock_err,
            mock_resp,
        ]

        client = OpenAIClient(
            api_key="key", model="m", max_retries=2, base_delay=0.01
        )
        result = client.create_message(
            messages=[{"role": "user", "content": "hi"}]
        )
        assert result.content[0].text == "ok"
        assert mock_sleep.call_count == 1

    @patch("src.models.openai_client.time.sleep")
    @patch("src.models.openai_client.OpenAI")
    def test_no_retry_on_4xx(self, mock_openai_cls, mock_sleep):
        from openai import APIError as OpenAIAPIError

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        mock_err = OpenAIAPIError(
            message="bad request",
            request=MagicMock(),
            body=None,
        )
        mock_err.status_code = 400
        mock_client.chat.completions.create.side_effect = mock_err

        client = OpenAIClient(api_key="key", model="m", max_retries=2)
        with pytest.raises(OpenAIAPIError):
            client.create_message(
                messages=[{"role": "user", "content": "hi"}]
            )
        assert mock_sleep.call_count == 0


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


class TestFactory:
    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False)
    def test_default_returns_claude(self):
        with patch.dict("os.environ", {"INSIGHT_LLM_PROVIDER": "claude"}, clear=False):
            from src.models.claude_client import ClaudeClient
            client = create_llm_client()
            assert isinstance(client, ClaudeClient)

    @patch("src.models.openai_client.OpenAI")
    def test_openai_provider(self, mock_openai_cls):
        with patch.dict(
            "os.environ",
            {
                "INSIGHT_LLM_PROVIDER": "openai",
                "INSIGHT_OPENAI_API_KEY": "sk-test",
            },
            clear=False,
        ):
            client = create_llm_client()
            assert isinstance(client, OpenAIClient)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            create_llm_client(provider="gemini")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False)
    def test_explicit_provider_overrides_env(self):
        with patch.dict(
            "os.environ", {"INSIGHT_LLM_PROVIDER": "openai"}, clear=False
        ):
            from src.models.claude_client import ClaudeClient
            client = create_llm_client(provider="claude")
            assert isinstance(client, ClaudeClient)
