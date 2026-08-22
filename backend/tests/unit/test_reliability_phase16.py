"""Phase 16 reliability, scoring, experiments, and circuit tests."""

from uuid import uuid4

from app.modules.reliability.circuit import CircuitBreakerLogic
from app.modules.reliability.experiments import assign_experiment_variant
from app.modules.reliability.optimizer import apply_safe_change, build_recommendations
from app.modules.reliability.scoring import compute_performance_score


def test_circuit_opens_after_threshold_and_half_opens() -> None:
    breaker = CircuitBreakerLogic(failure_threshold=3, success_threshold=1, open_seconds=10)
    now = 100.0
    assert breaker.allow("stt", now=now) is True
    breaker.record_failure("stt", "timeout", now=now)
    breaker.record_failure("stt", "timeout", now=now)
    snap = breaker.record_failure("stt", "timeout", now=now)
    assert snap.state == "open"
    assert breaker.allow("stt", now=now + 1) is False
    assert breaker.allow("stt", now=now + 11) is True
    restored = breaker.record_success("stt", now=now + 12)
    assert restored.state == "closed"


def test_experiment_assignment_is_deterministic_and_tenant_scoped_by_ids() -> None:
    campaign = uuid4()
    contact = uuid4()
    config = {
        "enabled": True,
        "variants": [
            {"name": "A", "agent_version": 1, "weight": 50},
            {"name": "B", "agent_version": 2, "weight": 50},
        ],
    }
    first = assign_experiment_variant(
        campaign_id=campaign, contact_id=contact, call_id=None, experiment_config=config
    )
    second = assign_experiment_variant(
        campaign_id=campaign, contact_id=contact, call_id=None, experiment_config=config
    )
    assert first is not None and second is not None
    assert first["name"] == second["name"]
    other = assign_experiment_variant(
        campaign_id=uuid4(), contact_id=contact, call_id=None, experiment_config=config
    )
    assert other is not None
    disabled = assign_experiment_variant(
        campaign_id=campaign, contact_id=contact, call_id=None, experiment_config={"enabled": False}
    )
    assert disabled is None


def test_performance_score_is_explainable_and_not_csat() -> None:
    empty = compute_performance_score({"total_calls": 0})
    assert empty["score"] == 0
    assert empty["csat_claimed"] is False
    scored = compute_performance_score(
        {
            "total_calls": 10,
            "completed_calls": 8,
            "resolved_calls": 6,
            "failed_calls": 1,
            "tool_attempts": 10,
            "tool_successes": 9,
            "repetition_rate": 0.1,
            "unsupported_answer_rate": 0.0,
            "avg_response_latency_ms": 1200,
        }
    )
    assert 0 < scored["score"] <= 100
    assert scored["csat_claimed"] is False
    assert "completion" in scored["weights"]
    assert scored["metrics"]["total_calls"] == 10


def test_optimization_recommendations_and_safe_concurrency_bounds() -> None:
    recs = build_recommendations(
        campaign_id="c1",
        agent_id="a1",
        stats={
            "total_calls": 20,
            "voicemail_calls": 10,
            "failed_calls": 8,
            "completed_calls": 5,
            "tool_attempts": 10,
            "tool_successes": 4,
        },
        current_concurrency=4,
        max_concurrency_cap=8,
    )
    assert any(item["category"] == "campaign_calling_window" for item in recs)
    concurrency = next(item for item in recs if item["category"] == "campaign_concurrency")
    assert apply_safe_change(4, concurrency["proposed_change"], 8) == 3
    assert apply_safe_change(1, {"action": "adjust_concurrency", "delta": -1, "min": 1, "max": 8}, 8) is None
    assert apply_safe_change(3, {"action": "change_prompt"}, 8) is None
