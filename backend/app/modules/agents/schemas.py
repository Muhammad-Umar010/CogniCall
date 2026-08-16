"""Agent Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import TimestampSchema


class AgentCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    voice_id: str | None = None
    system_prompt: str | None = None


class AgentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    voice_id: str | None = None
    system_prompt: str | None = None
    status: str | None = None
    is_active: bool | None = None


class AgentResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    voice_id: str | None
    system_prompt: str | None
    status: str
    is_active: bool
    phone_number: str | None = None


class AgentDeployRequest(BaseModel):
    phone_number: str | None = None
