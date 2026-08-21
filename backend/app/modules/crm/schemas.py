"""CRM Pydantic schemas — never include provider tokens."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CrmIntegrationResponse(BaseModel):
    id: UUID | None = None
    provider: str
    name: str
    status: str
    is_connected: bool
    configuration_required: bool = False
    provider_account_id: str | None = None
    connected_at: datetime | None = None
    create_contact_if_missing: bool = True


class CrmConnectResponse(BaseModel):
    status: str
    provider: str
    authorization_url: str | None = None
    message: str | None = None


class CrmContactResponse(BaseModel):
    phone_number: str | None = None
    external_contact_id: str | None = None
    external_contact_type: str | None = None
    display_name: str | None = None
    source: str | None = None


class CrmSyncJobResponse(BaseModel):
    id: UUID | None = None
    provider: str
    status: str
    attempts: int = 0
    error_message: str | None = None
    provider_object_id: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    contact: CrmContactResponse | None = None


class CallCrmResponse(BaseModel):
    call_id: UUID
    connected_providers: list[str]
    jobs: list[CrmSyncJobResponse]


class ManualSyncRequest(BaseModel):
    force: bool = False
    provider: str | None = None
