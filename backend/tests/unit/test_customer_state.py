"""Lifecycle transition rules."""

from app.modules.customers.state import InvalidLifecycleTransition, apply_transition, can_transition


def test_allowed_and_rejected_transitions():
    assert can_transition("new", "interested")
    assert apply_transition("new", "interested", source="human") == "interested"
    try:
        apply_transition("new", "converted", source="human")
        assert False
    except InvalidLifecycleTransition:
        pass


def test_ai_cannot_overwrite_verified_state():
    try:
        apply_transition(
            "active",
            "retention",
            source="ai_inference",
            confidence=0.9,
            current_source="human",
        )
        assert False
    except InvalidLifecycleTransition:
        pass
    try:
        apply_transition("new", "interested", source="ai_inference", confidence=0.2)
        assert False
    except InvalidLifecycleTransition:
        pass
    assert apply_transition("new", "interested", source="ai_inference", confidence=0.9) == "interested"
