"""Phase 17 AI autonomy: safety, proposals, and decision pipeline."""

from app.autonomy.analysis import generate_proposals
from app.autonomy.decision import decide
from app.autonomy.safety import NEVER_AUTONOMOUS, SAFE, classify_change, validate_proposal


def test_safety_rejects_never_autonomous_guardrail_disable() -> None:
    result = classify_change({"action": "disable_guardrails"})
    assert result["safety_class"] == NEVER_AUTONOMOUS
    assert result["allowed"] is False
    assert validate_proposal({"action": "disable_guardrails"})["status"] == "rejected"


def test_safety_allows_bounded_verbosity() -> None:
    result = classify_change({"action": "adjust_verbosity", "value": "concise"})
    assert result["safety_class"] == SAFE
    assert result["automatic_allowed"] is True


def test_generate_proposals_from_evidence_only() -> None:
    empty = generate_proposals({})
    assert empty == []
    proposals = generate_proposals({"turns": 10, "repeated_agent_turns": 3, "duration_seconds": 500})
    actions = {item["action"] for item in proposals}
    assert "adjust_verbosity" in actions
    assert "adjust_max_call_seconds" in actions
    assert all("safety" in item for item in proposals)


def test_decision_does_not_auto_apply_policy_changes() -> None:
    blocked = decide({"action": "change_prompt"}, automatic=True, policy_auto_apply_safe=True)
    assert blocked["apply"] is False
    assert blocked["decision"] == "require_approval"
    allowed = decide(
        {"action": "adjust_verbosity", "value": "concise"},
        automatic=True,
        policy_auto_apply_safe=True,
    )
    assert allowed["apply"] is True
    assert allowed["decision"] == "create_version_and_deploy"
    rejected = decide({"action": "disable_security"}, automatic=True, policy_auto_apply_safe=True)
    assert rejected["decision"] == "reject"
