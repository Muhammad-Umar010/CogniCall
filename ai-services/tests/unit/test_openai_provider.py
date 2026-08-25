"""Test OpenAI provider adapter."""

from app.providers.openai.adapter import OpenAIProvider
from app.providers.protocols import LLMMessage, ToolCall


def test_openai_provider_name():
    provider = OpenAIProvider()
    assert provider.provider_name == "openai"


def test_openai_messages_include_tool_calls():
    provider = OpenAIProvider(api_key="sk-test")
    encoded = provider._to_openai_messages(
        [
            LLMMessage(
                role="assistant",
                content="",
                tool_calls=[ToolCall(id="tc-1", name="knowledge_search", arguments={"query": "hours"})],
            ),
            LLMMessage(role="tool", content="TOOL_FAILED", tool_call_id="tc-1"),
        ]
    )
    assert encoded[0]["tool_calls"][0]["function"]["name"] == "knowledge_search"
    assert encoded[0]["content"] is None
    assert encoded[1]["tool_call_id"] == "tc-1"
