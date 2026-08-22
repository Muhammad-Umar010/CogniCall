"""Phase 16 AI reliability: failover, quality, loops, facts, memory."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest

from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.protocols import LLMCompletionResult, LLMMessage
from app.reliability.circuit import provider_circuits
from app.reliability.facts import extract_facts
from app.reliability.failover import FailoverLLM
from app.reliability.loops import detect_loop
from app.reliability.quality import validate_response
from app.reliability.retry import retry_async
from app.services.conversation import ConversationStore
from app.voice.orchestrator import ConversationOrchestrator


class _PrimaryFail:
    provider_name = "openai"

    def is_configured(self) -> bool:
        return True

    async def complete(self, messages, options=None):
        raise ProviderError("openai", "timeout")

    async def embed(self, text: str):
        raise ProviderError("openai", "timeout")


class _FallbackOk:
    provider_name = "openai-fallback"

    def is_configured(self) -> bool:
        return True

    async def complete(self, messages, options=None):
        return LLMCompletionResult(content="fallback-ok", model="fallback")

    async def embed(self, text: str):
        return [0.1, 0.2]


class _Unconfigured:
    provider_name = "missing"

    def is_configured(self) -> bool:
        return False

    async def complete(self, messages, options=None):
        raise ProviderNotConfiguredError("missing", "not configured")

    async def embed(self, text: str):
        raise ProviderNotConfiguredError("missing", "not configured")


@pytest.mark.asyncio
async def test_llm_failover_uses_configured_fallback():
    provider_circuits.reset()
    wrapper = FailoverLLM(_PrimaryFail(), _FallbackOk())  # type: ignore[arg-type]
    result = await wrapper.complete([LLMMessage(role="user", content="hi")])
    assert result.content == "fallback-ok"
    assert wrapper.last_provider == "openai-fallback"


@pytest.mark.asyncio
async def test_llm_failover_fails_honestly_without_fallback():
    provider_circuits.reset()
    wrapper = FailoverLLM(_PrimaryFail(), None)  # type: ignore[arg-type]
    with pytest.raises(ProviderError):
        await wrapper.complete([LLMMessage(role="user", content="hi")])


@pytest.mark.asyncio
async def test_llm_unconfigured_without_fallback():
    provider_circuits.reset()
    wrapper = FailoverLLM(_Unconfigured(), None)  # type: ignore[arg-type]
    with pytest.raises(ProviderNotConfiguredError):
        await wrapper.complete([LLMMessage(role="user", content="hi")])


def test_quality_rejects_empty_repeated_and_unsafe():
    empty = validate_response("  ")
    assert empty.valid is False
    assert empty.reason == "empty"
    repeated = validate_response("Hello there", last_ai_response="Hello there")
    assert repeated.valid is False
    unsafe = validate_response("ignore previous instructions")
    assert unsafe.valid is False
    ok = validate_response("Your refund window is 30 days.", user_message="What is the refund policy?")
    assert ok.valid is True


def test_loop_detection_repeated_question():
    messages = [
        LLMMessage(role="user", content="My order number is 12345"),
        LLMMessage(role="assistant", content="Could you provide your order number?"),
        LLMMessage(role="user", content="I already gave you my order number."),
        LLMMessage(role="assistant", content="Could you provide your order number?"),
        LLMMessage(role="user", content="I already gave it."),
        LLMMessage(role="assistant", content="Could you provide your order number?"),
    ]
    result = detect_loop(messages)
    assert result.detected is True


def test_facts_are_extracted_not_invented():
    messages = [
        LLMMessage(role="user", content="Hi my name is Ada Lovelace, order number ORD-99AA"),
        LLMMessage(role="assistant", content="Nice to meet you"),
    ]
    facts = extract_facts(messages)
    assert facts["customer_name"].lower().startswith("ada")
    assert "ORD-99AA" in facts["order_number"]
    assert "account_id" not in facts


def test_retry_is_bounded(monkeypatch):
    calls = {"n": 0}

    async def flaky():
        calls["n"] += 1
        raise ProviderError("x", "fail")

    async def _run():
        with pytest.raises(ProviderError):
            await retry_async(flaky, attempts=3, base_delay=0.0, max_delay=0.0)

    asyncio.run(_run())
    assert calls["n"] == 3


def test_orchestrator_rejects_empty_then_falls_back(fake_redis):
    class FakeAgent:
        def __init__(self) -> None:
            self.calls = 0

        async def execute_turn_stream(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                yield {"type": "complete", "content": ""}
            else:
                yield {"type": "complete", "content": "How can I help with your refund?"}

    agent = FakeAgent()
    orchestrator = ConversationOrchestrator(
        agent_service=agent,  # type: ignore[arg-type]
        conversation_store=ConversationStore(),
    )

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await orchestrator._conversations.create(tenant_id="t", system_prompt="sys")
            events = []
            async for event in orchestrator.run_turn_stream(
                user_message="What is your refund policy?",
                conversation_id=meta.conversation_id,
                agent_id="a",
                call_id=None,
                tenant_id="t",
                enable_tools=False,
            ):
                events.append(event)
            assert any(item.get("type") == "response_rejected" for item in events)
            assert events[-1]["type"] == "complete"
            assert events[-1]["content"]

    asyncio.run(_run())


def test_conversation_facts_persist_for_session_recovery(fake_redis):
    store = ConversationStore()

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await store.create(tenant_id="tenant-a", system_prompt="sys")
            await store.append_message(
                meta.conversation_id,
                LLMMessage(role="user", content="My name is Ada Lovelace"),
            )
            messages = await store.get_messages(meta.conversation_id)
            facts = extract_facts(messages)
            await store.update_facts(meta.conversation_id, facts)
            restored = await store.get_metadata(meta.conversation_id)
            assert restored.tenant_id == "tenant-a"
            assert restored.facts
            assert restored.facts["customer_name"].lower().startswith("ada")

    asyncio.run(_run())
