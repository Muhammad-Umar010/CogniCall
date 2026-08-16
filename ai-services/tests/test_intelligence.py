"""Call intelligence analyzer tests."""

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.intelligence.schemas import AnalyzeCallRequest
from app.intelligence.service import CallIntelligenceAnalyzer
from app.providers.protocols import LLMCompletionResult


MOCK_LLM_JSON = {
    "summary": "Customer asked about order status and received an update.",
    "short_summary": "Order status update provided.",
    "outcome": "information_provided",
    "outcome_confidence": 0.88,
    "outcome_reason": "Agent provided tracking info",
    "primary_intent": "order_status",
    "intent_confidence": 0.9,
    "secondary_intents": [],
    "overall_sentiment": "positive",
    "sentiment_score": 0.6,
    "sentiment_confidence": 0.85,
    "sentiment_reason": "Customer satisfied",
    "topics": [{"name": "shipping", "confidence": 0.9, "reference_text": "tracking number"}],
    "action_items": [],
    "agent_performance_eval": {"resolution_achieved": True},
    "quality_score": 88.0,
    "quality_dimensions": [{"name": "helpfulness", "score": 90}],
    "handoff_inference": {"requested_human": False, "escalation_indicators": []},
}


@pytest.mark.asyncio
async def test_analyze_returns_structured_result():
    analyzer = CallIntelligenceAnalyzer()
    mock_llm = AsyncMock()
    mock_llm.is_configured.return_value = True
    mock_llm.provider_name = "openai"
    mock_llm.complete = AsyncMock(
        return_value=LLMCompletionResult(
            content=json.dumps(MOCK_LLM_JSON),
            model="gpt-4o",
        )
    )
    analyzer._llm = mock_llm

    request = AnalyzeCallRequest(
        call_id="call-1",
        tenant_id="tenant-1",
        agent_id="agent-1",
        call_status="completed",
        call_direction="inbound",
        transcript="caller: Where is my order?\nassistant: It shipped yesterday.",
    )
    response = await analyzer.analyze(request)
    assert response.status == "completed"
    assert response.result is not None
    assert response.result.outcome == "information_provided"
    assert response.result.primary_intent == "order_status"


@pytest.mark.asyncio
async def test_analyze_configuration_required(unconfigured_llm):
    analyzer = CallIntelligenceAnalyzer()
    analyzer._llm = unconfigured_llm
    request = AnalyzeCallRequest(
        call_id="c1",
        tenant_id="t1",
        agent_id="a1",
        call_status="completed",
        call_direction="inbound",
        transcript="hello",
    )
    response = await analyzer.analyze(request)
    assert response.status == "configuration_required"
    assert "OPENAI_API_KEY" in (response.configuration_required or [])


@pytest.mark.asyncio
async def test_analyze_empty_transcript_fails():
    analyzer = CallIntelligenceAnalyzer()
    mock_llm = AsyncMock()
    mock_llm.is_configured.return_value = True
    analyzer._llm = mock_llm
    request = AnalyzeCallRequest(
        call_id="c1",
        tenant_id="t1",
        agent_id="a1",
        call_status="completed",
        call_direction="inbound",
        transcript="",
    )
    response = await analyzer.analyze(request)
    assert response.status == "failed"
    assert "transcript" in (response.error or "").lower()


@pytest.mark.asyncio
async def test_analyze_malformed_json_fails():
    analyzer = CallIntelligenceAnalyzer()
    mock_llm = AsyncMock()
    mock_llm.is_configured.return_value = True
    mock_llm.complete = AsyncMock(
        return_value=LLMCompletionResult(content="not json", model="gpt-4o")
    )
    analyzer._llm = mock_llm
    request = AnalyzeCallRequest(
        call_id="c1",
        tenant_id="t1",
        agent_id="a1",
        call_status="completed",
        call_direction="inbound",
        transcript="caller: hi",
    )
    response = await analyzer.analyze(request)
    assert response.status == "failed"
