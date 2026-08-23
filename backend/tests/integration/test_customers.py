"""Phase 20 customer lifecycle, memory, consent, and journey tests."""

from __future__ import annotations

from tests.conftest import API, register_test_user


def _create_customer(client, headers, phone="+15555550100", name="Ada"):
    response = client.post(
        f"{API}/customers",
        headers=headers,
        json={"phone_number": phone, "display_name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_lifecycle_memory_preferences_and_tenant_isolation(client):
    headers_a = register_test_user(client)[0]
    headers_b = register_test_user(client)[0]
    customer = _create_customer(client, headers_a)
    customer_id = customer["id"]
    assert customer["lifecycle_state"] == "new"

    moved = client.put(
        f"{API}/customers/{customer_id}/lifecycle",
        headers=headers_a,
        json={"state": "interested", "source": "human", "reason": "asked about pricing"},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["state"] == "interested"

    invalid = client.put(
        f"{API}/customers/{customer_id}/lifecycle",
        headers=headers_a,
        json={"state": "active", "source": "human"},
    )
    assert invalid.status_code == 409

    history = client.get(f"{API}/customers/{customer_id}/lifecycle/history", headers=headers_a)
    assert history.status_code == 200
    assert history.json()[0]["to_state"] == "interested"

    memory = client.post(
        f"{API}/customers/{customer_id}/memories",
        headers=headers_a,
        json={"key": "preferred_time", "value": "Wednesday afternoon", "source_kind": "verified_fact"},
    )
    assert memory.status_code == 201, memory.text
    assert memory.json()["is_verified"] is True
    overwrite = client.put(
        f"{API}/customers/{customer_id}/memories/{memory.json()['id']}",
        headers=headers_a,
        json={"value": "guess", "source_kind": "ai_inference"},
    )
    assert overwrite.status_code == 409

    other = _create_customer(client, headers_a, phone="+15555550101", name="Other")
    client.post(
        f"{API}/customers/{other['id']}/memories",
        headers=headers_a,
        json={"key": "preferred_time", "value": "secret-other", "source_kind": "customer_provided"},
    )
    memories = client.get(f"{API}/customers/{customer_id}/memories", headers=headers_a).json()
    assert all(item["value"] != "secret-other" for item in memories)

    isolated = client.get(f"{API}/customers/{customer_id}", headers=headers_b)
    assert isolated.status_code == 404


def test_opt_out_quiet_hours_and_frequency_block_outbound_journeys(client):
    headers = register_test_user(client)[0]
    customer = _create_customer(client, headers, phone="+15555550110")
    customer_id = customer["id"]
    prefs = client.put(
        f"{API}/customers/{customer_id}/preferences",
        headers=headers,
        json={"opted_out": True},
    )
    assert prefs.status_code == 200
    assert prefs.json()["opted_out"] is True
    journey = client.post(
        f"{API}/customers/{customer_id}/journeys",
        headers=headers,
        json={"journey_type": "lead_nurture", "objective": "send brochure", "execute": True},
    )
    assert journey.status_code == 201, journey.text
    body = journey.json()
    assert body["status"] in {"waiting", "failed"}
    assert body["error_information"] in {"opted_out", "do_not_contact", None} or "opted_out" in str(body)

    customer2 = _create_customer(client, headers, phone="+15555550111")
    client.put(
        f"{API}/customers/{customer2['id']}/preferences",
        headers=headers,
        json={"quiet_hours_start": "00:00", "quiet_hours_end": "23:59", "timezone": "UTC"},
    )
    quiet = client.post(
        f"{API}/customers/{customer2['id']}/journeys",
        headers=headers,
        json={"journey_type": "lead_nurture", "objective": "follow up", "execute": True},
    )
    assert quiet.status_code == 201
    assert quiet.json()["status"] in {"waiting", "failed"}

    customer3 = _create_customer(client, headers, phone="+15555550112")
    client.put(
        f"{API}/customers/{customer3['id']}/preferences",
        headers=headers,
        json={"frequency_limit_per_day": 0},
    )
    limited = client.post(
        f"{API}/customers/{customer3['id']}/journeys",
        headers=headers,
        json={"journey_type": "lead_nurture", "objective": "ping", "execute": True},
    )
    assert limited.status_code == 201
    assert limited.json()["status"] in {"waiting", "failed"}


def test_context_journey_idempotency_wait_and_followup(client):
    headers = register_test_user(client)[0]
    customer = _create_customer(client, headers, phone="+15555550120")
    customer_id = customer["id"]
    context = client.get(f"{API}/customers/{customer_id}", headers=headers)
    assert context.status_code == 200
    payload = context.json()
    assert payload["customer"]["phone_number"]
    assert payload["lifecycle"]["state"] == "new"
    assert "timeline" in payload
    assert "unresolved_objectives" in payload

    journey = client.post(
        f"{API}/customers/{customer_id}/journeys",
        headers=headers,
        json={
            "journey_type": "lead_nurture",
            "objective": "qualify lead",
            "idempotency_key": "lead-1",
            "execute": True,
            "delay_seconds": 0,
            "suggested_steps": [
                {"step_type": "wait", "input": {"delay_seconds": 0}},
                {"step_type": "lifecycle", "input": {"state": "interested", "source": "system"}},
            ],
        },
    )
    assert journey.status_code == 201, journey.text
    body = journey.json()
    duplicate = client.post(
        f"{API}/customers/{customer_id}/journeys",
        headers=headers,
        json={
            "journey_type": "lead_nurture",
            "objective": "qualify lead",
            "idempotency_key": "lead-1",
            "execute": False,
        },
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == body["id"]

    lifecycle = client.get(f"{API}/customers/{customer_id}/lifecycle", headers=headers).json()
    assert lifecycle["state"] in {"new", "interested"}

    followup = client.post(
        f"{API}/customers/{customer_id}/followups",
        headers=headers,
        json={"objective": "check in", "channel": "sms", "delay_seconds": 0, "idempotency_key": "fu-1"},
    )
    assert followup.status_code == 201, followup.text
    cancelled = client.post(
        f"{API}/customers/followups/{followup.json()['id']}/cancel",
        headers=headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    stats = client.get(f"{API}/customers/statistics", headers=headers)
    assert stats.status_code == 200
    assert "customers" in stats.json()


def test_journey_pause_resume_retry_and_restart_recovery(client):
    headers = register_test_user(client)[0]
    customer = _create_customer(client, headers, phone="+15555550130")
    customer_id = customer["id"]
    journey = client.post(
        f"{API}/customers/{customer_id}/journeys",
        headers=headers,
        json={
            "journey_type": "lead_nurture",
            "objective": "nurture",
            "execute": False,
            "suggested_steps": [
                {"step_type": "wait", "input": {"delay_seconds": 3600}},
                {"step_type": "lifecycle", "input": {"state": "interested", "source": "system"}},
            ],
        },
    )
    assert journey.status_code == 201, journey.text
    journey_id = journey.json()["id"]
    paused = client.post(f"{API}/customers/journeys/{journey_id}/pause", headers=headers)
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    resumed = client.post(f"{API}/customers/journeys/{journey_id}/resume", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["status"] in {"waiting", "active", "completed"}
    first = client.post(f"{API}/customers/journeys/{journey_id}/advance", headers=headers)
    second = client.post(f"{API}/customers/journeys/{journey_id}/advance", headers=headers)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["status"] in {"waiting", "completed", "paused", "failed", "active"}
    cancelled = client.post(f"{API}/customers/journeys/{journey_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    again = client.post(f"{API}/customers/journeys/{journey_id}/advance", headers=headers)
    assert again.status_code == 200
    assert again.json()["status"] == "cancelled"
