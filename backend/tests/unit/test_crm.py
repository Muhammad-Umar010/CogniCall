"""CRM integration, OAuth, encryption, matching, and sync tests."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import pytest
from starlette.testclient import TestClient

from app.core.exceptions.handlers import NotFoundError
from app.main import app
from app.modules.crm.crypto import decrypt_secret, encrypt_secret
from app.modules.crm.oauth import consume_oauth_state, create_oauth_state
from app.modules.crm.phone import caller_phone, normalize_phone
from app.modules.crm.providers.base import ContactMatch, TokenBundle
from app.modules.crm.providers.factory import get_crm_provider
from app.modules.crm.providers.hubspot import HubSpotProvider
from app.modules.crm.providers.salesforce import SalesforceProvider
from app.modules.telephony.factory import reset_telephony_provider, set_telephony_provider
from tests.conftest import API, register_test_user
from tests.unit.test_intelligence import MOCK_INTEL_RESULT
from tests.unit.test_telephony import MockTwilioProvider

INTERNAL_HEADERS = {"X-Internal-Token": "test-internal-key"}


def _configure_crm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HUBSPOT_CLIENT_ID", "hs-client")
    monkeypatch.setenv("HUBSPOT_CLIENT_SECRET", "hs-secret")
    monkeypatch.setenv("SALESFORCE_CLIENT_ID", "sf-client")
    monkeypatch.setenv("SALESFORCE_CLIENT_SECRET", "sf-secret")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-crm-secret")


def _connect_hubspot(client, headers, monkeypatch) -> None:
    connect = client.get(f"{API}/crm/hubspot/connect", headers=headers)
    assert connect.status_code == 200
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]

    async def fake_exchange(self, code: str) -> TokenBundle:
        return TokenBundle(
            access_token="access-1",
            refresh_token="refresh-1",
            expires_in=3600,
            extra={"hub_id": "123"},
        )

    monkeypatch.setattr(HubSpotProvider, "exchange_code", fake_exchange)
    callback = client.get(
        f"{API}/crm/hubspot/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code in (302, 307)


def _create_call(client, headers, agent) -> dict:
    return client.post(
        f"{API}/calls/outbound",
        headers=headers,
        json={"agent_id": agent["id"], "phone_number": "+15559870000"},
    ).json()


def _deploy_agent(client, headers, name: str = "CRM Agent") -> dict:
    agent = client.post(f"{API}/agents/", headers=headers, json={"name": name}).json()
    phone = f"+1555{uuid.uuid4().int % 10000000:07d}"
    client.post(
        f"{API}/agents/{agent['id']}/deploy",
        headers=headers,
        json={"phone_number": phone},
    )
    return agent


@pytest.fixture
def mock_twilio():
    provider = MockTwilioProvider()
    reset_telephony_provider()
    set_telephony_provider(provider)
    yield provider
    reset_telephony_provider()


class TestFactoryAndConfig:
    def test_factory(self):
        assert get_crm_provider("hubspot").provider_name == "hubspot"
        assert get_crm_provider("salesforce").provider_name == "salesforce"
        with pytest.raises(NotFoundError):
            get_crm_provider("zendesk")

    def test_hubspot_configuration_required(self, client, monkeypatch):
        monkeypatch.setenv("HUBSPOT_CLIENT_ID", "")
        monkeypatch.setenv("HUBSPOT_CLIENT_SECRET", "")
        headers, _ = register_test_user(client)
        listing = client.get(f"{API}/crm/integrations", headers=headers)
        assert listing.status_code == 200
        hubspot = next(item for item in listing.json() if item["provider"] == "hubspot")
        assert hubspot["configuration_required"] is True
        assert hubspot["is_connected"] is False
        connect = client.get(f"{API}/crm/hubspot/connect", headers=headers)
        assert connect.status_code == 200
        assert connect.json()["status"] == "configuration_required"
        assert connect.json()["authorization_url"] is None

    def test_salesforce_configuration_required(self, client, monkeypatch):
        monkeypatch.setenv("SALESFORCE_CLIENT_ID", "")
        monkeypatch.setenv("SALESFORCE_CLIENT_SECRET", "")
        headers, _ = register_test_user(client)
        listing = client.get(f"{API}/crm/integrations", headers=headers)
        salesforce = next(item for item in listing.json() if item["provider"] == "salesforce")
        assert salesforce["configuration_required"] is True
        connect = client.get(f"{API}/crm/salesforce/connect", headers=headers)
        assert connect.json()["status"] == "configuration_required"


class TestEncryptionAndPhone:
    def test_encrypt_decrypt_roundtrip(self):
        token = encrypt_secret("super-secret-token")
        assert token != "super-secret-token"
        assert decrypt_secret(token) == "super-secret-token"

    def test_normalize_phone(self):
        assert normalize_phone("(555) 123-4567") == "+15551234567"
        assert normalize_phone("+44 7700 900123") == "+447700900123"
        assert (
            caller_phone(
                direction="inbound",
                phone_number="+15550001111",
                from_number="+15552223333",
                to_number="+15554445555",
            )
            == "+15552223333"
        )


class TestOAuthState:
    @pytest.fixture(autouse=True)
    async def _reset_redis(self):
        from app.core.redis.client import close_redis

        await close_redis()
        yield
        await close_redis()

    async def test_create_consume_and_reject_reuse(self):
        tenant_id = uuid.uuid4()
        user_id = uuid.uuid4()
        state = await create_oauth_state(
            tenant_id=tenant_id, provider="hubspot", user_id=user_id
        )
        payload = await consume_oauth_state(state, "hubspot")
        assert payload["tenant_id"] == str(tenant_id)
        with pytest.raises(Exception):
            await consume_oauth_state(state, "hubspot")

    async def test_provider_mismatch(self):
        state = await create_oauth_state(
            tenant_id=uuid.uuid4(), provider="hubspot", user_id=uuid.uuid4()
        )
        with pytest.raises(Exception):
            await consume_oauth_state(state, "salesforce")

    async def test_expired_state(self):
        from app.core.redis.client import get_redis

        state = await create_oauth_state(
            tenant_id=uuid.uuid4(), provider="hubspot", user_id=uuid.uuid4()
        )
        redis = await get_redis()
        await redis.expire(f"crm:oauth:state:{state}", 0)
        with pytest.raises(Exception):
            await consume_oauth_state(state, "hubspot")


class TestCrmAPI:
    def test_oauth_connect_and_callback(self, client, monkeypatch):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        _connect_hubspot(client, headers, monkeypatch)
        listing = client.get(f"{API}/crm/integrations", headers=headers)
        hubspot = next(item for item in listing.json() if item["provider"] == "hubspot")
        assert hubspot["is_connected"] is True
        assert hubspot["provider_account_id"] == "123"
        dumped = str(listing.json())
        assert "access-1" not in dumped
        assert "refresh-1" not in dumped
        assert "access_token" not in dumped

        other_headers, _ = register_test_user(client)
        other = client.get(f"{API}/crm/integrations", headers=other_headers).json()
        other_hs = next(item for item in other if item["provider"] == "hubspot")
        assert other_hs["is_connected"] is False

    def test_oauth_tenant_isolation_on_disconnect(self, client, monkeypatch):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        _connect_hubspot(client, headers, monkeypatch)
        other, _ = register_test_user(client)
        denied = client.post(f"{API}/crm/hubspot/disconnect", headers=other)
        assert denied.status_code == 404

    def test_oauth_callback_rejects_reused_state(self, client, monkeypatch):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        connect = client.get(f"{API}/crm/hubspot/connect", headers=headers)
        state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]

        async def fake_exchange(self, code: str) -> TokenBundle:
            return TokenBundle(access_token="a", refresh_token="r", extra={"hub_id": "1"})

        monkeypatch.setattr(HubSpotProvider, "exchange_code", fake_exchange)
        first = client.get(
            f"{API}/crm/hubspot/callback",
            params={"code": "c", "state": state},
            follow_redirects=False,
        )
        second = client.get(
            f"{API}/crm/hubspot/callback",
            params={"code": "c", "state": state},
            follow_redirects=False,
        )
        assert first.status_code in (302, 307)
        assert "crm=error" in second.headers.get("location", "")


class TestMatchingAndSync:
    def test_contact_search_create_and_idempotent_sync(
        self, client, monkeypatch, mock_twilio
    ):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        _connect_hubspot(client, headers, monkeypatch)

        search = AsyncMock(return_value=None)
        create = AsyncMock(
            return_value=ContactMatch(
                external_id="hs-99", contact_type="contact", created=True
            )
        )
        log_call = AsyncMock(return_value="call-obj-1")
        note = AsyncMock(return_value="note-1")
        monkeypatch.setattr(HubSpotProvider, "search_contact", search)
        monkeypatch.setattr(HubSpotProvider, "search_lead", AsyncMock(return_value=None))
        monkeypatch.setattr(HubSpotProvider, "create_contact", create)
        monkeypatch.setattr(HubSpotProvider, "log_call_activity", log_call)
        monkeypatch.setattr(HubSpotProvider, "add_intelligence_note", note)

        agent = _deploy_agent(client, headers)
        call = _create_call(client, headers, agent)

        first = client.post(f"{API}/calls/{call['id']}/crm/sync", headers=headers)
        assert first.status_code == 202
        crm = client.get(f"{API}/calls/{call['id']}/crm", headers=headers)
        assert crm.status_code == 200
        body = crm.json()
        assert body["jobs"][0]["status"] == "completed"
        assert body["jobs"][0]["contact"]["external_contact_id"] == "hs-99"
        assert create.await_count == 1
        assert log_call.await_count == 1

        second = client.post(f"{API}/calls/{call['id']}/crm/sync", headers=headers)
        assert second.status_code == 202
        assert create.await_count == 1
        assert log_call.await_count == 1

        events = client.get(f"{API}/calls/{call['id']}/events", headers=headers).json()
        types = {item["event_type"] for item in events}
        assert "crm.sync.started" in types
        assert "crm.sync.completed" in types
        assert "crm.contact.created" in types

        other, _ = register_test_user(client)
        isolated = client.get(f"{API}/calls/{call['id']}/crm", headers=other)
        assert isolated.status_code == 404

        async def boom(self, *args, **kwargs):
            raise RuntimeError("provider down")

        monkeypatch.setattr(HubSpotProvider, "log_call_activity", boom)
        failed_resp = client.post(
            f"{API}/calls/{call['id']}/crm/sync?force=true", headers=headers
        )
        assert failed_resp.status_code == 202
        failed = client.get(f"{API}/calls/{call['id']}/crm", headers=headers).json()
        assert failed["jobs"][0]["status"] == "failed"
        assert "access" not in (failed["jobs"][0]["error_message"] or "").lower()
        call_body = client.get(f"{API}/calls/{call['id']}", headers=headers)
        assert call_body.status_code == 200

    def test_contact_match_uses_existing_provider_record(
        self, client, monkeypatch, mock_twilio
    ):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        _connect_hubspot(client, headers, monkeypatch)
        search = AsyncMock(
            return_value=ContactMatch(
                external_id="hs-existing",
                contact_type="contact",
                display_name="Ada",
            )
        )
        create = AsyncMock()
        monkeypatch.setattr(HubSpotProvider, "search_contact", search)
        monkeypatch.setattr(HubSpotProvider, "search_lead", AsyncMock(return_value=None))
        monkeypatch.setattr(HubSpotProvider, "create_contact", create)
        monkeypatch.setattr(HubSpotProvider, "log_call_activity", AsyncMock(return_value="x"))
        monkeypatch.setattr(HubSpotProvider, "add_intelligence_note", AsyncMock(return_value="n"))
        agent = _deploy_agent(client, headers, "Match Agent")
        call = _create_call(client, headers, agent)
        client.post(f"{API}/calls/{call['id']}/crm/sync", headers=headers)
        body = client.get(f"{API}/calls/{call['id']}/crm", headers=headers).json()
        assert body["jobs"][0]["contact"]["external_contact_id"] == "hs-existing"
        create.assert_not_called()

    async def test_salesforce_search_async(self, monkeypatch):
        async def fake_api(self, method, path, access_token, extra, json_body=None):
            return {
                "records": [
                    {
                        "Id": "003xx",
                        "Name": "Ada",
                        "Phone": "+15551234567",
                        "MobilePhone": None,
                    }
                ]
            }

        monkeypatch.setattr(SalesforceProvider, "_api", fake_api)
        match = await SalesforceProvider().search_contact(
            "token", "+15551234567", {"instance_url": "https://ex.salesforce.com"}
        )
        assert match is not None
        assert match.external_id == "003xx"

    async def test_hubspot_search_async(self, monkeypatch):
        async def fake_api(self, method, path, access_token, json_body=None):
            return {
                "results": [
                    {
                        "id": "51",
                        "properties": {
                            "phone": "+15551234567",
                            "firstname": "Ada",
                            "lastname": "Lovelace",
                        },
                    }
                ]
            }

        monkeypatch.setattr(HubSpotProvider, "_api", fake_api)
        match = await HubSpotProvider().search_contact("token", "+15551234567", {})
        assert match is not None
        assert match.external_id == "51"

    def test_manual_sync_endpoint(self, client, monkeypatch, mock_twilio):
        _configure_crm(monkeypatch)
        headers, _ = register_test_user(client)
        agent = _deploy_agent(client, headers, "A")
        call = _create_call(client, headers, agent)
        resp = client.post(
            f"{API}/calls/{call['id']}/crm/sync?force=true", headers=headers
        )
        assert resp.status_code == 202
        status = client.get(
            f"{API}/calls/{call['id']}/crm/sync-status", headers=headers
        )
        assert status.status_code == 200


def test_schedule_from_intelligence(mock_twilio, monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "test-internal-key")
    from app.core.config.settings import get_settings

    get_settings.cache_clear()
    scheduled = {}

    def fake_schedule(call_id, tenant_id, **kwargs):
        scheduled["call_id"] = str(call_id)

    with TestClient(app) as client:
        headers, _ = register_test_user(client)
        me = client.get(f"{API}/users/me", headers=headers).json()
        agent = _deploy_agent(client, headers, "Intel CRM")
        with (
            patch(
                "app.modules.intelligence.processor.AIServicesClient.analyze_call_intelligence",
                new=AsyncMock(return_value=MOCK_INTEL_RESULT),
            ),
            patch("app.modules.crm.sync.schedule_crm_sync", fake_schedule),
        ):
            call = client.post(
                f"{API}/calls/outbound",
                headers=headers,
                json={"agent_id": agent["id"], "phone_number": "+15559876543"},
            ).json()
            client.post(
                f"{API}/internal/calls/{call['id']}/transcript",
                headers=INTERNAL_HEADERS,
                json={
                    "tenant_id": me["tenant_id"],
                    "speaker": "caller",
                    "role": "user",
                    "text": "I need help with billing",
                    "is_final": True,
                },
            )
            client.post(
                f"{API}/internal/calls/{call['id']}/finalize",
                headers=INTERNAL_HEADERS,
                json={
                    "tenant_id": me["tenant_id"],
                    "status": "completed",
                    "duration_seconds": 90,
                },
            )
    get_settings.cache_clear()
    assert scheduled.get("call_id")
