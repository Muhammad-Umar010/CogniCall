"""Phase 17 quality, safety, detection, versioning, experiments, and tenant isolation."""

from uuid import uuid4

from app.modules.autonomy.costs import estimate_call_cost
from app.modules.autonomy.detection import detect_failure_patterns
from app.modules.autonomy.knowledge import suggest_knowledge_action
from app.modules.autonomy.optimizer import build_agent_recommendations
from app.modules.autonomy.quality import ANALYSIS_VERSION, QUALITY_WEIGHTS, score_call_quality
from app.modules.autonomy.rca import hypothesize_root_cause
from app.modules.autonomy.safety import NEVER_AUTONOMOUS, REQUIRES_APPROVAL, SAFE, classify_change
from app.modules.reliability.experiments import assign_experiment_variant


def test_quality_score_is_versioned_and_does_not_fabricate() -> None:
    empty = score_call_quality({})
    assert empty["quality_score"] is None
    assert empty["analysis_version"] == ANALYSIS_VERSION
    assert empty["csat_claimed"] is False
    assert set(QUALITY_WEIGHTS) == {
        "resolution",
        "accuracy",
        "compliance",
        "efficiency",
        "sentiment",
        "tool_correctness",
        "knowledge_correctness",
    }
    scored = score_call_quality(
        {
            "call_status": "completed",
            "disposition": "COMPLETED",
            "intelligence_outcome": "resolved",
            "duration_seconds": 90,
            "conversation_turns": 6,
            "tool_attempts": 2,
            "tool_successes": 2,
            "knowledge_attempts": 1,
            "knowledge_hits": 1,
            "guardrail_violation": False,
            "hallucination_detected": False,
            "customer_sentiment": "positive",
            "sentiment_score": 0.6,
            "events_available": True,
        }
    )
    assert scored["quality_score"] is not None
    assert 0 < scored["quality_score"] <= 100
    failed = score_call_quality(
        {
            "call_status": "failed",
            "guardrail_violation": True,
            "hallucination_detected": True,
            "events_available": True,
        }
    )
    assert failed["compliance_score"] == 0
    assert failed["hallucination_detected"] is True


def test_safety_classification_blocks_never_autonomous() -> None:
    assert classify_change({"action": "disable_guardrails"})["safety_class"] == NEVER_AUTONOMOUS
    assert classify_change({"action": "change_billing"})["allowed"] is False
    greeting = classify_change({"action": "adjust_greeting_wording", "greeting": "Our refund policy is 100%."})
    assert greeting["safety_class"] == REQUIRES_APPROVAL
    safe = classify_change({"action": "adjust_silence_timeout", "seconds": 5})
    assert safe["safety_class"] == SAFE
    assert safe["automatic_allowed"] is True
    unbounded = classify_change({"action": "adjust_silence_timeout", "seconds": 90})
    assert unbounded["allowed"] is False


def test_failure_detection_ignores_small_samples() -> None:
    assert detect_failure_patterns({"total_calls": 3, "failed_calls": 3}) == []
    problems = detect_failure_patterns(
        {
            "total_calls": 20,
            "failed_calls": 8,
            "voicemail_calls": 10,
            "tool_attempts": 10,
            "tool_successes": 4,
            "unanswered_same_query_max": 9,
            "top_unanswered_query": "refund policy",
        }
    )
    types = {item["problem_type"] for item in problems}
    assert "high_voicemail_rate" in types
    assert "high_call_failure_rate" in types
    assert "repeated_unanswered_questions" in types
    rca = hypothesize_root_cause(next(item for item in problems if item["problem_type"] == "repeated_unanswered_questions"))
    assert rca["certainty_claimed"] is False
    assert rca["confidence"] < 1


def test_cost_marks_estimates_and_unavailable() -> None:
    missing = estimate_call_cost({})
    assert missing["pricing_mode"] == "unavailable"
    assert missing["estimated_cost"] is None
    estimated = estimate_call_cost({"duration_seconds": 60, "llm_tokens": 1000})
    assert estimated["pricing_mode"] == "estimated"
    assert estimated["rates_are_list_estimates"] is True
    configured = estimate_call_cost({"duration_seconds": 60, "llm_tokens": 1000}, configured_rates={"llm_per_1k_tokens": 0.01})
    assert configured["pricing_mode"] == "configured"


def test_knowledge_suggestions_do_not_invent_facts() -> None:
    suggestion = suggest_knowledge_action({"reason": "unanswered", "query": "What is the refund policy?", "occurrence_count": 12})
    assert suggestion["invents_facts"] is False
    assert suggestion["requires_human_content"] is True


def test_agent_recommendations_include_safety() -> None:
    recs = build_agent_recommendations(
        agent_id="a1",
        campaign_id="c1",
        stats={
            "total_calls": 20,
            "avg_duration_seconds": 500,
            "repetition_rate": 0.2,
            "failed_calls": 8,
            "completed_calls": 6,
            "max_concurrent_calls": 4,
        },
        current_config={"response_behavior": "detailed", "silence_timeout_seconds": 12},
    )
    assert recs
    assert all("safety_class" in item for item in recs)


def test_experiment_assignment_is_deterministic() -> None:
    campaign = uuid4()
    contact = uuid4()
    config = {
        "enabled": True,
        "variants": [
            {"name": "control", "agent_version": 1, "weight": 50},
            {"name": "variant", "agent_version": 2, "weight": 50},
        ],
    }
    first = assign_experiment_variant(campaign_id=campaign, contact_id=contact, call_id=None, experiment_config=config)
    second = assign_experiment_variant(campaign_id=campaign, contact_id=contact, call_id=None, experiment_config=config)
    assert first == second


def test_phase17_version_deploy_rollback_and_tenant_isolation(client) -> None:
    from tests.conftest import API, register_test_user

    headers, _ = register_test_user(client)
    other, _ = register_test_user(client)
    agent = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": "Opt Agent", "system_prompt": "Help", "greeting": "Hello there"},
    )
    assert agent.status_code == 201, agent.text
    agent_id = agent.json()["id"]
    first = client.post(f"{API}/agents/{agent_id}/publish", headers=headers)
    assert first.status_code == 200
    versions = client.get(f"{API}/agents/{agent_id}/versions", headers=headers).json()
    assert versions
    v1 = versions[0]["id"]
    deployed = client.post(
        f"{API}/agents/{agent_id}/versions/{v1}/deploy",
        headers=headers,
        json={"reason": "test_deploy"},
    )
    assert deployed.status_code == 200, deployed.text
    client.put(
        f"{API}/agents/{agent_id}",
        headers=headers,
        json={"greeting": "Hi, how can I help you today?"},
    )
    second = client.post(f"{API}/agents/{agent_id}/publish", headers=headers)
    assert second.status_code == 200
    versions = client.get(f"{API}/agents/{agent_id}/versions", headers=headers).json()
    assert len(versions) >= 2
    latest = max(versions, key=lambda row: row["version_number"])
    client.post(f"{API}/agents/{agent_id}/versions/{latest['id']}/deploy", headers=headers, json={})
    rolled = client.post(
        f"{API}/agents/{agent_id}/versions/{latest['id']}/rollback",
        headers=headers,
    )
    assert rolled.status_code == 200, rolled.text
    isolated = client.get(f"{API}/agents/{agent_id}/versions", headers=other)
    assert isolated.status_code == 404
    quality = client.get(f"{API}/quality/summary", headers=headers)
    assert quality.status_code == 200
    assert quality.json()["csat_claimed"] is False
    costs = client.get(f"{API}/costs/summary", headers=headers)
    assert costs.status_code == 200
    assert costs.json()["pricing_mode"] in {"unavailable", "estimated", "configured"}
    incidents = client.get(f"{API}/incidents", headers=headers)
    assert incidents.status_code == 200
    intel = client.get(f"{API}/operations/intelligence", headers=headers)
    assert intel.status_code == 200
    knowledge = client.get(f"{API}/knowledge/intelligence", headers=headers)
    assert knowledge.status_code == 200
    assert all(item.get("invents_facts") is False for item in knowledge.json())


def test_phase17_experiment_requires_campaign_and_stays_tenant_scoped(client) -> None:
    from tests.conftest import API, register_test_user

    headers, _ = register_test_user(client)
    other, _ = register_test_user(client)
    agent = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": "Exp Agent", "system_prompt": "Help"},
    ).json()
    client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    client.put(f"{API}/agents/{agent['id']}", headers=headers, json={"greeting": "Variant hello"})
    client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    versions = client.get(f"{API}/agents/{agent['id']}/versions", headers=headers).json()
    assert len(versions) >= 2
    left, right = versions[1]["id"], versions[0]["id"]
    created = client.post(
        f"{API}/experiments",
        headers=headers,
        json={
            "agent_id": agent["id"],
            "control_version_id": left,
            "variant_version_id": right,
            "control_weight": 50,
            "variant_weight": 50,
        },
    )
    assert created.status_code == 200, created.text
    experiment_id = created.json()["id"]
    start = client.post(f"{API}/experiments/{experiment_id}/start", headers=headers)
    assert start.status_code in {400, 403}
    stolen = client.get(f"{API}/experiments/{experiment_id}/metrics", headers=other)
    assert stolen.status_code == 404
    compare = client.get(
        f"{API}/agents/{agent['id']}/versions/compare",
        headers=headers,
        params={"left": left, "right": right},
    )
    assert compare.status_code == 200
    never = classify_change({"action": "grant_tools"})
    assert never["safety_class"] == NEVER_AUTONOMOUS

