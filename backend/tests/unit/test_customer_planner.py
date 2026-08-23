"""Journey planner uses catalog tools only and never verifies AI memory."""

from app.modules.campaigns.catalog import TOOL_IDS
from app.modules.customers.planner import classify_memory_source, next_action_plan, plan_journey


def test_appointment_plan_uses_catalog_tools():
    plan = plan_journey("appointment", objective="Book Wednesday at 3pm")
    tools = [step.get("tool_id") for step in plan["steps"] if step.get("tool_id")]
    assert tools
    assert all(tool in TOOL_IDS for tool in tools)
    assert "appointment_lookup" in tools
    assert "appointment_book" in tools
    assert "send_notification" in tools
    assert "invented_refund_rail" not in tools


def test_memory_classification_never_verifies_ai():
    kind, verified = classify_memory_source("ai_inference", 0.99)
    assert kind == "ai_inference"
    assert verified is False
    kind, verified = classify_memory_source("verified_fact")
    assert kind == "verified_fact"
    assert verified is True


def test_next_action_respects_opt_out():
    plan = next_action_plan(
        {
            "lifecycle": {"state": "interested"},
            "unresolved_objectives": ["schedule visit"],
            "preferences": {"opted_out": True, "preferred_channel": "sms"},
        }
    )
    assert plan["action"] == "none"
    assert plan["when"] == "never"
