"""Phase 20 AI customer planning: catalog tools, memory classification, opt-out."""

from app.customers.planner import classify_memory_source, compact_customer_context, next_action_plan, plan_journey
from app.execution.planner import KNOWN_TOOLS


def test_appointment_plan_uses_known_tools_only():
    plan = plan_journey("appointment", objective="Book Wednesday at 3pm")
    tools = [step.get("tool_id") for step in plan["steps"] if step.get("tool_id")]
    assert tools
    assert all(tool in KNOWN_TOOLS for tool in tools)
    assert "invented_refund_rail" not in tools


def test_memory_classification_never_verifies_ai():
    kind, verified = classify_memory_source("ai_inference", 0.99)
    assert kind == "ai_inference"
    assert verified is False
    kind, verified = classify_memory_source("verified_fact")
    assert kind == "verified_fact"
    assert verified is True


def test_next_action_and_context_respect_opt_out():
    context = {
        "customer": {"display_name": "Ada", "phone_number": "+15555550100"},
        "lifecycle": {"state": "interested", "source": "human"},
        "unresolved_objectives": ["schedule visit"],
        "preferences": {"opted_out": True, "preferred_channel": "sms"},
        "memories": [{"key": "time", "value": "Wednesday", "source_kind": "verified_fact", "is_verified": True}],
    }
    plan = next_action_plan(context)
    assert plan["action"] == "none"
    assert plan["when"] == "never"
    prompt = compact_customer_context(context)
    assert "opted_out" in prompt
    assert "Wednesday" in prompt
    assert "do not invent" in prompt
