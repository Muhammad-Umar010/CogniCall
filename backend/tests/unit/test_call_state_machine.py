"""Call state machine unit tests."""

import pytest

from app.modules.calls.state_machine import apply_transition, can_transition


@pytest.mark.parametrize(
    "current,new,expected",
    [
        ("queued", "initiating", True),
        ("initiating", "ringing", True),
        ("ringing", "in_progress", True),
        ("in_progress", "completed", True),
        ("queued", "failed", True),
        ("in_progress", "cancelled", True),
        ("completed", "ringing", False),
        ("failed", "in_progress", False),
        ("cancelled", "completed", False),
        ("handoff_pending", "ringing", False),
        ("handoff_pending", "completed", True),
        ("in_progress", "in_progress", True),
    ],
)
def test_can_transition(current: str, new: str, expected: bool) -> None:
    assert can_transition(current, new) is expected


def test_apply_transition_rejects_invalid() -> None:
    assert apply_transition("completed", "ringing") == "completed"
    assert apply_transition("ringing", "in_progress") == "in_progress"


def test_apply_transition_allows_failure_from_active() -> None:
    assert apply_transition("ringing", "failed") == "failed"
