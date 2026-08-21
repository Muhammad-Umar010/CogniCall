"""Agent Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import TimestampSchema


class AgentCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    voice_id: str | None = None
    system_prompt: str | None = None
    display_name: str | None = None
    language: str | None = None
    personality: str | None = None
    greeting: str | None = None
    closing_behavior: str | None = None
    conversation_style: str | None = None
    business_rules: dict | None = None
    operating_config: dict | None = None


class AgentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    voice_id: str | None = None
    system_prompt: str | None = None
    status: str | None = None
    is_active: bool | None = None
    display_name: str | None = None
    language: str | None = None
    personality: str | None = None
    greeting: str | None = None
    closing_behavior: str | None = None
    conversation_style: str | None = None
    business_rules: dict | None = None
    operating_config: dict | None = None
    phone_number: str | None = None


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
    display_name: str | None = None
    language: str = "en"
    personality: str | None = None
    greeting: str | None = None
    closing_behavior: str | None = None
    conversation_style: str | None = None
    business_rules: dict | None = None
    operating_config: dict | None = None
    published_at: datetime | None = None


class AgentDeployRequest(BaseModel):
    phone_number: str | None = None
