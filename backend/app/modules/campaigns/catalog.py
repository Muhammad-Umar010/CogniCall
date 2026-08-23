"""Authorized business-tool catalog.

Tools are identified by stable ids shared with ai-services. Execution happens
only after per-agent authorization. Missing credentials return
configuration_required — never a fake success.
"""

from __future__ import annotations

from typing import Any

from app.modules.campaigns.dispositions import DEFAULT_DISPOSITIONS
from app.modules.campaigns.state import (
    AGENT_LIFECYCLE_STATUSES,
    CAMPAIGN_MODES,
    CAMPAIGN_STATUSES,
    CAMPAIGN_TYPES,
    CONTACT_STATUSES,
)

DEFAULT_ENABLED_TOOLS = (
    "knowledge_search",
    "crm_lookup",
    "record_call_outcome",
    "check_operating_hours",
    "create_support_request",
)

FALLBACK_TOOL_ID = "exceptional_fallback"
TRANSFER_ALIAS = "transfer_call"

TOOL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "knowledge_search",
        "name": "Knowledge search",
        "description": "Retrieve assigned campaign/organization knowledge for the current request.",
        "category": "knowledge",
        "requires_configuration": False,
        "default_enabled": True,
        "executable": True,
    },
    {
        "id": "crm_lookup",
        "name": "CRM lookup",
        "description": "Look up a customer in the connected CRM by phone number.",
        "category": "crm",
        "requires_configuration": True,
        "default_enabled": True,
        "executable": True,
    },
    {
        "id": "crm_create_contact",
        "name": "CRM create contact",
        "description": "Create a CRM contact when lookup finds none and creation is allowed.",
        "category": "crm",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "crm_add_note",
        "name": "CRM add note",
        "description": "Add a note or activity to the matched CRM contact.",
        "category": "crm",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "record_call_outcome",
        "name": "Record call outcome",
        "description": "Persist a verified resolution outcome for the current production call.",
        "category": "resolution",
        "requires_configuration": False,
        "default_enabled": True,
        "executable": True,
    },
    {
        "id": "create_support_request",
        "name": "Create support request",
        "description": "Persist an internal support request / follow-up item for the organization.",
        "category": "resolution",
        "requires_configuration": False,
        "default_enabled": True,
        "executable": True,
    },
    {
        "id": "check_operating_hours",
        "name": "Check operating hours",
        "description": "Check whether the campaign is within configured operating hours.",
        "category": "campaign",
        "requires_configuration": False,
        "default_enabled": True,
        "executable": True,
    },
    {
        "id": "http_business_action",
        "name": "HTTP business action",
        "description": "POST to an organization-configured webhook to perform a real business action.",
        "category": "integration",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "appointment_lookup",
        "name": "Appointment lookup",
        "description": "Look up appointments via configured webhook. Returns configuration_required if unset.",
        "category": "integration",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "order_lookup",
        "name": "Order lookup",
        "description": "Look up orders via configured webhook. Returns configuration_required if unset.",
        "category": "integration",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "appointment_book",
        "name": "Appointment book",
        "description": "Book an appointment via configured webhook. Returns configuration_required if unset.",
        "category": "integration",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": "send_notification",
        "name": "Send notification",
        "description": "Send confirmation via configured webhook/email/SMS. Returns configuration_required if unset.",
        "category": "integration",
        "requires_configuration": True,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": FALLBACK_TOOL_ID,
        "name": "Exceptional human fallback",
        "description": "Optional exceptional safety fallback. Disabled unless the organization enables it.",
        "category": "safety",
        "requires_configuration": False,
        "default_enabled": False,
        "executable": True,
    },
    {
        "id": TRANSFER_ALIAS,
        "name": "Transfer call (alias)",
        "description": "Alias of exceptional_fallback. Not offered unless fallback is enabled.",
        "category": "safety",
        "requires_configuration": False,
        "default_enabled": False,
        "executable": True,
    },
]

TOOL_IDS = {item["id"] for item in TOOL_CATALOG}

RESOLUTION_OUTCOMES = (
    "autonomously_resolved",
    "unresolved",
    "exceptional_fallback",
    "customer_abandoned",
    "technical_failure",
    "provider_failure",
)

DEFAULT_GUARDRAILS = {
    "max_call_seconds": 600,
    "max_tool_calls": 5,
    "restricted_topics": [],
    "prohibited_actions": [],
    "pii_redaction": True,
    "knowledge_only_for_company_facts": True,
}

DEFAULT_RETRY_CONFIG = {
    "max_attempts": 3,
    "retry_delay_seconds": 300,
    "retryable_outcomes": ["NO_ANSWER", "BUSY", "TEMPORARY_FAILURE", "VOICEMAIL"],
    "non_retryable_outcomes": [
        "OPTED_OUT",
        "WRONG_NUMBER",
        "SALE_COMPLETED",
        "APPOINTMENT_BOOKED",
        "BILLING_RESOLVED",
        "INFORMATION_PROVIDED",
        "NOT_INTERESTED",
        "COMPLAINT",
    ],
}

DEFAULT_SCHEDULE_CONFIG = {
    "days": ["mon", "tue", "wed", "thu", "fri"],
    "windows": [{"start": "09:00", "end": "17:00"}],
}

CAMPAIGN_DISPOSITIONS = DEFAULT_DISPOSITIONS


def get_tool_definition(tool_id: str) -> dict[str, Any] | None:
    for item in TOOL_CATALOG:
        if item["id"] == tool_id:
            return item
    return None


def catalog_public() -> list[dict[str, Any]]:
    return [dict(item) for item in TOOL_CATALOG]
