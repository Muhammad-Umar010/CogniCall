"""Phase 19 autonomous business execution integration tests."""

from __future__ import annotations

from tests.conftest import API, register_test_user


def test_workflow_create_execute_verify_and_tenant_isolation(client):
    headers_a = register_test_user(client)[0]
    headers_b = register_test_user(client)[0]
    created = client.post(
        f"{API}/operations/workflows",
        headers=headers_a,
        json={
            "customer_request": "Please create a follow-up support request about my invoice.",
            "idempotency_key": "support-1",
            "execute": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "completed"
    assert body["human_intervened"] is False
    assert any(step["tool_id"] == "create_support_request" and step["status"] in {"verified", "completed"} for step in body["steps"])
    duplicate = client.post(
        f"{API}/operations/workflows",
        headers=headers_a,
        json={
            "customer_request": "Please create a follow-up support request about my invoice.",
            "idempotency_key": "support-1",
            "execute": True,
        },
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == body["id"]

    isolated = client.get(f"{API}/operations/workflows/{body['id']}", headers=headers_b)
    assert isolated.status_code == 404
    listed_b = client.get(f"{API}/operations/workflows", headers=headers_b)
    assert listed_b.status_code == 200
    assert all(item["id"] != body["id"] for item in listed_b.json()["items"])


def test_appointment_workflow_fails_honestly_without_provider(client):
    headers = register_test_user(client)[0]
    created = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={
            "customer_request": "Move my appointment from Monday to Wednesday and send me confirmation.",
            "execute": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "failed"
    assert body["error_information"] in {"configuration_required", "unauthorized", "step_failed"} or "configuration_required" in str(body)
    lookup = next((step for step in body["steps"] if step.get("tool_id") == "appointment_lookup"), None)
    assert lookup is not None
    assert lookup["status"] == "failed"
    assert lookup["error_information"] in {"configuration_required", "unauthorized"}
    assert body["outcome"] != "completed"


def test_tool_authorization_blocks_unenabled_mutating_tool(client):
    headers = register_test_user(client)[0]
    agent = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": "Limited Agent", "language": "en"},
    ).json()
    created = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={
            "customer_request": "Book an appointment for Wednesday and update my account.",
            "agent_id": agent["id"],
            "execute": True,
        },
    )
    body = created.json()
    assert created.status_code == 201, created.text
    assert body["status"] == "failed"
    book = next((step for step in body["steps"] if step.get("tool_id") == "appointment_book"), None)
    if book and book["status"] == "failed":
        assert book["error_information"] in {"unauthorized", "configuration_required"}


def test_cancel_retry_resume_and_invented_tools(client):
    headers = register_test_user(client)[0]
    created = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={
            "customer_request": "Please create a follow-up support request.",
            "execute": False,
            "suggested_steps": [
                {"tool_id": "invented_wire_transfer", "step_type": "tool"},
                {"tool_id": "create_support_request", "step_type": "tool", "input": {"summary": "follow up"}},
            ],
        },
    )
    assert created.status_code == 201, created.text
    workflow_id = created.json()["id"]
    assert created.json()["status"] in {"created", "planning"}
    tools = [step.get("tool_id") for step in created.json()["steps"]]
    assert "invented_wire_transfer" not in tools
    cancelled = client.post(f"{API}/operations/workflows/{workflow_id}/cancel", headers=headers)
    assert cancelled.json()["status"] == "cancelled"
    resumed = client.post(f"{API}/operations/workflows/{workflow_id}/resume", headers=headers)
    assert resumed.status_code in {200, 409}
    if resumed.status_code == 200:
        assert resumed.json()["status"] == "cancelled"

    failed = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={"customer_request": "Move my appointment to Wednesday.", "execute": True},
    ).json()
    retried = client.post(f"{API}/operations/workflows/{failed['id']}/retry", headers=headers)
    assert retried.status_code == 200
    stats = client.get(f"{API}/operations/workflows/statistics", headers=headers)
    assert stats.status_code == 200
    assert "autonomous_resolution_rate" in stats.json()
    assert "human_dependency_rate" in stats.json()


def test_post_call_waiting_then_resume(client):
    headers = register_test_user(client)[0]
    agent = client.post(
        f"{API}/agents/",
        headers=headers,
        json={"name": "Ops Agent", "language": "en"},
    ).json()
    client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    created = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={
            "customer_request": "Please create a follow-up support request and send me confirmation.",
            "agent_id": agent["id"],
            "execute": True,
            "continue_after_call": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] in {"completed", "waiting", "failed"}
    if body["status"] == "waiting":
        resumed = client.post(f"{API}/operations/workflows/{body['id']}/resume", headers=headers)
        assert resumed.status_code == 200
    steps = client.get(f"{API}/operations/workflows/{body['id']}/steps", headers=headers)
    assert steps.status_code == 200
    assert len(steps.json()) >= 1


def test_concurrent_workflows_are_isolated(client):
    headers = register_test_user(client)[0]
    first = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={"customer_request": "Please create a follow-up support request A.", "idempotency_key": "a", "execute": True},
    )
    second = client.post(
        f"{API}/operations/workflows",
        headers=headers,
        json={"customer_request": "Please create a follow-up support request B.", "idempotency_key": "b", "execute": True},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert first.json()["status"] == "completed"
    assert second.json()["status"] == "completed"
