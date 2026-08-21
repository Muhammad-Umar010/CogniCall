"""Test data factories for backend tests."""

import uuid
from datetime import UTC, datetime


def make_tenant_data(name: str = "Test Org", slug: str = "test-org") -> dict:
    return {
        "id": uuid.uuid4(),
        "name": name,
        "slug": slug,
        "plan": "free_trial",
        "is_active": True,
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }


def make_user_data(email: str = "test@example.com", tenant_id: uuid.UUID | None = None) -> dict:
    return {
        "id": uuid.uuid4(),
        "tenant_id": tenant_id or uuid.uuid4(),
        "email": email,
        "hashed_password": "$2b$12$placeholder",
        "full_name": "Test User",
        "role": "owner",
        "is_active": True,
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }


def make_agent_data(tenant_id: uuid.UUID | None = None, name: str = "Test Agent") -> dict:
    return {
        "id": uuid.uuid4(),
        "tenant_id": tenant_id or uuid.uuid4(),
        "name": name,
        "description": "Test agent description",
        "status": "draft",
        "is_active": False,
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }
