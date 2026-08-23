"""Phase 18 workforce routing unit tests."""

from uuid import uuid4

from app.modules.autonomy.safety import REQUIRES_APPROVAL, classify_change
from app.modules.workforce.capabilities import detect_intent, detect_language, normalize_capabilities
from app.modules.workforce.routing import AgentCandidate, RoutingRequest, route_conversation


def _candidate(**overrides) -> AgentCandidate:
    data = dict(
        agent_id=uuid4(),
        name="Agent",
        capabilities=["support"],
        languages=["en"],
        knowledge_domains=["support"],
        authorized_tools=["crm_lookup", "knowledge_search"],
        availability="available",
        is_active=True,
        status="deployed",
        priority=50,
        max_concurrency=2,
        active_calls=0,
    )
    data.update(overrides)
    return AgentCandidate(**data)


def test_capability_normalization_and_intent_detection():
    assert normalize_capabilities(["Billing", "unknown"]) == ["billing"]
    detected = detect_intent("I need to pay my invoice")
    assert detected["intent"] == "billing"
    assert "billing" in detected["required_capabilities"]
    assert detect_language("hola por favor gracias") == "es"


def test_explicit_rule_is_deterministic():
    billing = _candidate(name="Billing", capabilities=["billing"], knowledge_domains=["billing"])
    support = _candidate(name="Support", capabilities=["support"])
    result = route_conversation(
        candidates=[support, billing],
        request=RoutingRequest(utterance="I have a billing question about my invoice"),
        rules=[
            {
                "id": uuid4(),
                "priority": 200,
                "enabled": True,
                "match": {"intent": "billing"},
                "target_agent_id": billing.agent_id,
                "target_capability": "billing",
            }
        ],
    )
    assert result.selected_agent_id == billing.agent_id
    assert result.routing_reason == "explicit_rule"
    assert result.confidence == 1.0


def test_priority_and_capacity_prefer_available_qualified_agent():
    busy = _candidate(
        name="Busy billing",
        capabilities=["billing"],
        knowledge_domains=["billing"],
        max_concurrency=1,
        active_calls=1,
        priority=90,
    )
    free = _candidate(
        name="Free billing",
        capabilities=["billing"],
        knowledge_domains=["billing"],
        max_concurrency=2,
        active_calls=0,
        priority=40,
    )
    result = route_conversation(
        candidates=[busy, free],
        request=RoutingRequest(utterance="refund my last payment", customer_priority=80),
    )
    assert result.selected_agent_id == free.agent_id


def test_language_and_knowledge_filters():
    english = _candidate(name="EN", capabilities=["claims"], languages=["en"], knowledge_domains=["insurance_claims"])
    spanish = _candidate(name="ES", capabilities=["claims"], languages=["es"], knowledge_domains=["insurance_claims"])
    result = route_conversation(
        candidates=[english, spanish],
        request=RoutingRequest(utterance="necesito ayuda con un claim", language="es", required_knowledge=["insurance_claims"]),
    )
    assert result.selected_agent_id == spanish.agent_id


def test_tool_authorization_and_llm_suggestion_rejected():
    support = _candidate(name="Support", capabilities=["support"], authorized_tools=["crm_lookup"])
    billing = _candidate(
        name="Billing",
        capabilities=["billing"],
        knowledge_domains=["billing"],
        authorized_tools=["crm_lookup", "knowledge_search"],
    )
    result = route_conversation(
        candidates=[support, billing],
        request=RoutingRequest(
            utterance="I need my invoice",
            suggested_agent_id=support.agent_id,
            required_tools=["knowledge_search"],
        ),
    )
    assert result.selected_agent_id == billing.agent_id
    assert result.rejected_suggestion is True
    assert result.routing_reason == "suggestion_rejected_not_capable"


def test_routing_change_requires_approval():
    safety = classify_change({"action": "adjust_routing_rule", "intent": "billing"})
    assert safety["safety_class"] == REQUIRES_APPROVAL
    assert safety["automatic_allowed"] is False
