"""Tenant Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import TimestampSchema


class TenantResponse(TimestampSchema):
    id: UUID
    name: str
    slug: str
    plan: str
    is_active: bool


class TenantUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)


class TenantMemberResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool


class InviteMemberRequest(BaseModel):
    email: str
    role: str = "member"
