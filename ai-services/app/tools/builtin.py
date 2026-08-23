"""Built-in tools — authorized backend execution, never fake success."""

from __future__ import annotations

import json
from typing import Any

from app.clients.backend import BackendClient
from app.tools.base import Tool


class BackendDelegatedTool(Tool):
    """Executes an authorized business action via backend internal API."""

    def __init__(
        self,
        tool_name: str,
        tool_description: str,
        properties: dict[str, Any] | None = None,
        required: list[str] | None = None,
    ) -> None:
        self._name = tool_name
        self._description = tool_description
        self._properties = properties or {
            "query": {"type": "string", "description": "Lookup or action input"},
        }
        self._required = required or []

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    def schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": self._properties,
            "required": self._required,
        }

    async def execute(
        self,
        arguments: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ) -> str:
        ctx = context or {}
        tenant_id = ctx.get("tenant_id")
        if not tenant_id:
            raise RuntimeError(f"Tool '{self._name}' requires tenant context.")
        authorized = set(ctx.get("authorized_tools") or [])
        if authorized and self._name not in authorized and self._name != "knowledge_search":
            raise RuntimeError(f"Tool '{self._name}' is not authorized for this agent.")
        client = BackendClient()
        result = await client.execute_tool(
            tenant_id=str(tenant_id),
            tool_id=self._name,
            arguments=arguments,
            agent_id=ctx.get("agent_id"),
            campaign_id=ctx.get("campaign_id"),
            call_id=ctx.get("call_id"),
            practice_session_id=ctx.get("practice_session_id"),
            is_practice=bool(ctx.get("is_practice")),
        )
        if not result.get("success"):
            error = result.get("error") or result.get("output") or "Tool execution failed"
            required = result.get("configuration_required")
            if required:
                raise RuntimeError(
                    f"configuration_required={required}: {error}"
                )
            raise RuntimeError(error)
        return result.get("output") or json.dumps(result.get("result") or {})


class TransferCallTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "transfer_call",
            "Exceptional human fallback alias. Only available when the organization enabled fallback.",
            properties={
                "reason": {"type": "string", "description": "Reason for exceptional fallback"},
                "department": {"type": "string", "description": "Target department"},
            },
            required=["reason"],
        )


class ExceptionalFallbackTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "exceptional_fallback",
            "Optional exceptional safety fallback. Do not use because of uncertainty.",
            properties={
                "reason": {"type": "string", "description": "Safety reason"},
            },
            required=["reason"],
        )


class AppointmentLookupTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "appointment_lookup",
            "Look up appointments via configured webhook. Returns configuration_required if unset.",
            properties={"query": {"type": "string", "description": "Appointment lookup query"}},
            required=["query"],
        )


class AppointmentBookTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "appointment_book",
            "Book an appointment via configured webhook. Returns configuration_required if unset.",
            properties={
                "query": {"type": "string", "description": "Appointment booking details"},
                "payload": {"type": "object", "description": "Structured booking payload"},
            },
        )


class OrderLookupTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "order_lookup",
            "Look up orders via configured webhook. Returns configuration_required if unset.",
            properties={"query": {"type": "string", "description": "Order identifier or query"}},
            required=["query"],
        )


class CRMLookupTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "crm_lookup",
            "Look up customer records in the connected CRM.",
            properties={
                "phone_number": {"type": "string", "description": "Customer phone number"},
                "query": {"type": "string", "description": "Fallback lookup query"},
            },
        )


class CRMCreateContactTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "crm_create_contact",
            "Create a CRM contact when lookup finds none.",
            properties={"phone_number": {"type": "string", "description": "Customer phone number"}},
            required=["phone_number"],
        )


class CRMAddNoteTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "crm_add_note",
            "Add a note to the matched CRM contact.",
            properties={"note": {"type": "string", "description": "Note text"}},
            required=["note"],
        )


class RecordCallOutcomeTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "record_call_outcome",
            "Persist a verified resolution outcome. Use autonomously_resolved only after a verified action.",
            properties={
                "outcome": {
                    "type": "string",
                    "description": "autonomously_resolved, unresolved, exceptional_fallback, customer_abandoned, technical_failure, provider_failure",
                },
                "explanation": {"type": "string", "description": "What was resolved and how it was verified"},
                "verified_action": {"type": "boolean", "description": "True only if a business action was verified"},
            },
            required=["outcome"],
        )


class CreateSupportRequestTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "create_support_request",
            "Persist an internal support request / follow-up item.",
            properties={
                "summary": {"type": "string", "description": "Short request summary"},
                "details": {"type": "string", "description": "Additional details"},
            },
            required=["summary"],
        )


class CheckOperatingHoursTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "check_operating_hours",
            "Check whether the campaign is within configured operating hours.",
            properties={},
            required=[],
        )


class SendNotificationTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "send_notification",
            "Send confirmation via configured webhook/email/SMS. Returns configuration_required if unset.",
            properties={
                "message": {"type": "string", "description": "Notification body"},
                "channel": {"type": "string", "description": "email, sms, or webhook"},
            },
            required=["message"],
        )


class HttpBusinessActionTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "http_business_action",
            "POST to an organization-configured webhook to perform a real business action.",
            properties={
                "payload": {"type": "object", "description": "Action payload"},
            },
        )


class CustomerLookupTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "customer_lookup",
            "Look up customer profile via CRM lookup.",
            properties={"query": {"type": "string", "description": "Customer identifier"}},
        )


class AccountLookupTool(BackendDelegatedTool):
    def __init__(self) -> None:
        super().__init__(
            "account_lookup",
            "Look up account details via configured HTTP business action.",
            properties={"query": {"type": "string", "description": "Account identifier"}},
        )
