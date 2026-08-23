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
    speaking_style: str | None = None
    response_behavior: str | None = None
    interruption_sensitivity: str | None = None
    silence_timeout_seconds: int | None = None
    max_call_duration_seconds: int | None = None
    business_rules: dict | None = None
    operating_config: dict | None = None
    capabilities: list[str] | None = None
    supported_languages: list[str] | None = None
    knowledge_domains: list[str] | None = None
    max_concurrency: int | None = Field(default=None, ge=1, le=100)
    availability: str | None = None
    routing_priority: int | None = Field(default=None, ge=0, le=100)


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
    speaking_style: str | None = None
    response_behavior: str | None = None
    interruption_sensitivity: str | None = None
    silence_timeout_seconds: int | None = None
    max_call_duration_seconds: int | None = None
    business_rules: dict | None = None
    operating_config: dict | None = None
    phone_number: str | None = None
    capabilities: list[str] | None = None
    supported_languages: list[str] | None = None
    knowledge_domains: list[str] | None = None
    max_concurrency: int | None = Field(default=None, ge=1, le=100)
    availability: str | None = None
    routing_priority: int | None = Field(default=None, ge=0, le=100)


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
    current_version: int = 0
    capabilities: list | None = None
    supported_languages: list | None = None
    knowledge_domains: list | None = None
    max_concurrency: int = 1
    availability: str = "available"
    routing_priority: int = 50

    @property
    def speaking_style(self) -> str | None:
        return (self.operating_config or {}).get("speaking_style")

    @property
    def response_behavior(self) -> str | None:
        return (self.operating_config or {}).get("response_behavior")


class AgentDeployRequest(BaseModel):
    phone_number: str | None = None
