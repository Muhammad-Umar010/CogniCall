"""Built-in tool stubs — require external integrations to perform real operations."""

from typing import Any

from app.tools.base import Tool


class _ExternalDependencyTool(Tool):
    """Base for tools that depend on external systems not yet connected."""

    def __init__(self, tool_name: str, tool_description: str) -> None:
        self._name = tool_name
        self._description = tool_description

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    def schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search or lookup query"},
            },
            "required": ["query"],
        }

    async def execute(
        self,
        arguments: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ) -> str:
        return (
            f"Tool '{self._name}' requires external integration that is not yet configured. "
            f"Arguments received: {arguments}"
        )


class TransferCallTool(_ExternalDependencyTool):
    def __init__(self) -> None:
        super().__init__("transfer_call", "Transfer the active call to a human agent or department.")

    def schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Reason for transfer"},
                "department": {"type": "string", "description": "Target department"},
            },
            "required": ["reason"],
        }


class AppointmentLookupTool(_ExternalDependencyTool):
    def __init__(self) -> None:
        super().__init__("appointment_lookup", "Look up appointment availability or records.")


class CRMLookupTool(_ExternalDependencyTool):
    def __init__(self) -> None:
        super().__init__("crm_lookup", "Look up customer records in the connected CRM.")


class CustomerLookupTool(_ExternalDependencyTool):
    def __init__(self) -> None:
        super().__init__("customer_lookup", "Look up customer profile by identifier.")


class AccountLookupTool(_ExternalDependencyTool):
    def __init__(self) -> None:
        super().__init__("account_lookup", "Look up account details and status.")
