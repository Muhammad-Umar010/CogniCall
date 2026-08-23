"""Phase 19 autonomous workflow state and planner unit tests."""

from app.modules.execution.planner import plan_request, should_create_workflow, validate_plan_steps
from app.modules.execution.state import InvalidWorkflowTransition, apply_transition, can_transition


def test_state_transitions_reject_invalid():
    assert can_transition("created", "planning")
    assert apply_transition("planning", "executing") == "executing"
    assert apply_transition("failed", "executing") == "executing"
    try:
        apply_transition("completed", "executing")
        assert False
    except InvalidWorkflowTransition:
        pass
    try:
        apply_transition("cancelled", "planning")
        assert False
    except InvalidWorkflowTransition:
        pass


def test_planner_uses_catalog_tools_only():
    plan = plan_request("Move my appointment from Monday to Wednesday and send me confirmation.")
    tools = [step.get("tool_id") for step in plan["steps"] if step.get("tool_id")]
    assert "appointment_lookup" in tools
    assert "appointment_book" in tools
    assert "send_notification" in tools
    book = next(step for step in plan["steps"] if step.get("tool_id") == "appointment_book")
    assert book["requires_verification"] is True
    assert book["verify_tool_id"] == "appointment_lookup"


def test_planner_drops_invented_tools():
    steps = validate_plan_steps(
        [
            {"tool_id": "invented_payment_tool", "step_type": "tool"},
            {"tool_id": "create_support_request", "step_type": "tool", "input": {"summary": "help"}},
        ]
    )
    assert [step["tool_id"] for step in steps] == ["create_support_request"]


def test_planner_should_create_only_for_business_requests():
    assert should_create_workflow("Move my appointment to Wednesday and send confirmation")
    assert not should_create_workflow("hello")
