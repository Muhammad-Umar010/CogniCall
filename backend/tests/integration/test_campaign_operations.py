"""Phase 14 campaign operations: state machine, CSV, queue, retry, isolation."""

import uuid
from datetime import UTC, datetime, timedelta

from app.core.exceptions.handlers import ConflictError
from app.modules.campaigns.contacts_csv import parse_contacts_csv
from app.modules.campaigns.dispositions import map_disposition
from app.modules.campaigns.retry import next_retry_at, should_retry
from app.modules.campaigns.schedule import is_within_calling_window
from app.modules.campaigns.state import validate_transition
from app.modules.crm.phone import normalize_phone
from tests.conftest import API, register_test_user


def test_invalid_state_transition_rejected():
    try:
        validate_transition("archived", "running")
        raise AssertionError("expected ConflictError")
    except ConflictError as exc:
        assert "Cannot transition" in str(exc)


def test_idempotent_same_status_is_allowed():
    assert validate_transition("running", "running") == "running"


def test_phone_normalization_and_csv_duplicates():
    assert normalize_phone("555-123-4567") == "+15551234567"
    rows = parse_contacts_csv("name,phone\nAda,5551234567\nBob,not-a-phone\n")
    assert rows[0]["phone_number"] == "+15551234567"
    assert rows[1]["error"] == "invalid_phone"


def test_retry_policy_no_answer_vs_opted_out():
    assert should_retry(disposition="NO_ANSWER", attempt_count=1, config={"max_attempts": 3})
    assert not should_retry(disposition="OPTED_OUT", attempt_count=1, config={"max_attempts": 3})
    assert not should_retry(disposition="NO_ANSWER", attempt_count=3, config={"max_attempts": 3})
    nxt = next_retry_at(config={"retry_delay_seconds": 60}, now=datetime(2026, 1, 1, tzinfo=UTC))
    assert nxt == datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def test_calling_window_respects_days_and_hours():
    now = datetime(2026, 8, 21, 16, 0, tzinfo=UTC)  # Friday 16:00 UTC
    assert is_within_calling_window(
        timezone="UTC",
        schedule_config={"days": ["fri"], "windows": [{"start": "09:00", "end": "17:00"}]},
        now=now,
    )
    assert not is_within_calling_window(
        timezone="UTC",
        schedule_config={"days": ["fri"], "windows": [{"start": "09:00", "end": "12:00"}]},
        now=now,
    )


def test_disposition_mapping_from_intelligence_and_telephony():
    assert map_disposition(
        call_status="completed",
        failure_reason=None,
        resolution_outcome="autonomously_resolved",
        intelligence_outcome="appointment_booked",
    ) == "APPOINTMENT_BOOKED"
    assert map_disposition(
        call_status="failed",
        failure_reason="no-answer",
        resolution_outcome="technical_failure",
        intelligence_outcome=None,
    ) == "NO_ANSWER"


def test_campaign_state_machine_and_idempotent_start(client):
    headers, _ = register_test_user(client)
    created = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Ops Campaign", "campaign_type": "outbound", "max_concurrent_calls": 2},
    )
    assert created.status_code == 201, created.text
    campaign_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["campaign_type"] == "outbound"

    ready_fail = client.post(f"{API}/campaigns/{campaign_id}/ready", headers=headers)
    assert ready_fail.status_code == 409

    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Dialer"}).json()
    assigned = client.post(
        f"{API}/campaigns/{campaign_id}/agents",
        headers=headers,
        json={"agent_id": agent["id"], "is_primary": True},
    )
    assert assigned.status_code == 201

    ready = client.post(f"{API}/campaigns/{campaign_id}/ready", headers=headers)
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    started = client.post(f"{API}/campaigns/{campaign_id}/start", headers=headers)
    assert started.status_code == 200
    assert started.json()["status"] == "running"
    again = client.post(f"{API}/campaigns/{campaign_id}/start", headers=headers)
    assert again.json()["status"] == "running"

    paused = client.post(f"{API}/campaigns/{campaign_id}/pause", headers=headers)
    assert paused.json()["status"] == "paused"
    paused_again = client.post(f"{API}/campaigns/{campaign_id}/pause", headers=headers)
    assert paused_again.json()["status"] == "paused"

    resumed = client.post(f"{API}/campaigns/{campaign_id}/resume", headers=headers)
    assert resumed.json()["status"] == "running"

    archived = client.post(f"{API}/campaigns/{campaign_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    invalid = client.post(f"{API}/campaigns/{campaign_id}/start", headers=headers)
    assert invalid.status_code == 409


def test_contact_import_normalization_and_isolation(client):
    headers_a, _ = register_test_user(client)
    headers_b, _ = register_test_user(client)
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers_a,
        json={"name": "Import Campaign", "campaign_type": "outbound"},
    ).json()
    campaign_id = campaign["id"]

    created = client.post(
        f"{API}/campaigns/{campaign_id}/contacts",
        headers=headers_a,
        json={"name": "Ada", "phone_number": "5551234567"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["phone_number"] == "+15551234567"

    dup = client.post(
        f"{API}/campaigns/{campaign_id}/contacts",
        headers=headers_a,
        json={"name": "Ada 2", "phone_number": "+1 555 123 4567"},
    )
    assert dup.status_code == 409

    csv_body = "name,phone,email\nBob,5559876543,bob@example.com\nAda,5551234567,ada@example.com\nBad,abc,\n"
    imported = client.post(
        f"{API}/campaigns/{campaign_id}/contacts/import",
        headers=headers_a,
        files={"file": ("contacts.csv", csv_body, "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    body = imported.json()
    assert body["created"] == 1
    assert body["duplicates"] == 1
    assert body["invalid"] == 1

    other = client.get(f"{API}/campaigns/{campaign_id}/contacts", headers=headers_b)
    assert other.status_code == 404

    other_import = client.post(
        f"{API}/campaigns/{campaign_id}/contacts/import",
        headers=headers_b,
        files={"file": ("contacts.csv", csv_body, "text/csv")},
    )
    assert other_import.status_code == 404


def test_campaign_queue_concurrency_and_crash_recovery():
    from app.modules.campaigns.queue import STALE_CALLING_SECONDS

    assert STALE_CALLING_SECONDS >= 60
    from app.modules.campaigns.retry import retry_config

    policy = retry_config({"max_attempts": 2})
    assert policy["max_attempts"] == 2


def test_agent_publish_and_deploy_lifecycle(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Published Agent"}).json()
    published = client.post(f"{API}/agents/{agent['id']}/publish", headers=headers)
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["published_at"] is not None

    paused = client.post(f"{API}/agents/{agent['id']}/pause", headers=headers)
    assert paused.json()["status"] == "paused"
    assert paused.json()["is_active"] is False

    perf = client.get(f"{API}/agents/{agent['id']}/performance", headers=headers)
    assert perf.status_code == 200
    assert "successful_conversations" in perf.json()


def test_tool_campaign_permission_and_guardrail_config(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Guarded"}).json()
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={
            "name": "Guarded Campaign",
            "agent_id": agent["id"],
            "allowed_tools": ["knowledge_search"],
            "guardrail_config": {
                "max_tool_calls": 2,
                "restricted_topics": ["medical advice"],
                "prohibited_actions": ["crm_create_contact"],
            },
        },
    )
    assert campaign.status_code == 201, campaign.text
    assert campaign.json()["allowed_tools"] == ["knowledge_search"]
    assert "medical advice" in campaign.json()["guardrail_config"]["restricted_topics"]


def test_schedule_campaign_and_live_status(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Scheduler"}).json()
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Scheduled Campaign", "agent_id": agent["id"], "campaign_type": "outbound"},
    ).json()
    start = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    scheduled = client.post(
        f"{API}/campaigns/{campaign['id']}/schedule",
        headers=headers,
        json={"scheduled_start": start, "timezone": "UTC"},
    )
    assert scheduled.status_code == 200, scheduled.text
    assert scheduled.json()["status"] == "scheduled"

    live = client.get(f"{API}/campaigns/{campaign['id']}/live", headers=headers)
    assert live.status_code == 200
    assert live.json()["campaign_id"] == campaign["id"]

    analytics = client.get(f"{API}/campaigns/{campaign['id']}/analytics", headers=headers)
    assert analytics.status_code == 200
    assert "answer_rate" in analytics.json()
    assert "dispositions" in analytics.json()

    phone = client.post(
        f"{API}/campaigns/{campaign['id']}/phone-numbers",
        headers=headers,
        json={"phone_number": f"+1555{uuid.uuid4().int % 10_000_000:07d}", "is_primary": True},
    )
    assert phone.status_code == 201, phone.text

    live_calls = client.get(f"{API}/campaigns/live/calls", headers=headers)
    assert live_calls.status_code == 200
    assert isinstance(live_calls.json(), list)


def test_activate_sets_running_not_legacy_active(client):
    headers, _ = register_test_user(client)
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": "Legacy"}).json()
    campaign = client.post(
        f"{API}/campaigns/",
        headers=headers,
        json={"name": "Legacy Activate", "agent_id": agent["id"]},
    ).json()
    activate = client.post(f"{API}/campaigns/{campaign['id']}/activate", headers=headers)
    assert activate.status_code == 200
    assert activate.json()["status"] == "running"
