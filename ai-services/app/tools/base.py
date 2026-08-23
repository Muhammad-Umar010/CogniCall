"""Tool/function calling framework."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ToolResult:
    tool_call_id: str
    name: str
    output: str
    success: bool = True
    error: str | None = None


class Tool(ABC):
    """Base class for agent tools."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    def schema(self) -> dict[str, Any]: ...

    @abstractmethod
    async def execute(
        self,
        arguments: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ) -> str: ...

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.schema(),
            },
        }


class ToolRegistry:
    """Registry of available agent tools."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[Tool]:
        return list(self._tools.values())

    def openai_tools(self, allowed: set[str] | None = None) -> list[dict[str, Any]]:
        tools = self._tools.values()
        if allowed is not None:
            tools = [tool for tool in tools if tool.name in allowed]
        return [tool.to_openai_tool() for tool in tools]

    async def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        tool_call_id: str,
        *,
        context: dict[str, Any] | None = None,
    ) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(
                tool_call_id=tool_call_id,
                name=name,
                output="",
                success=False,
                error=f"Unknown tool: {name}",
            )
        try:
            output = await tool.execute(arguments, context=context)
            return ToolResult(tool_call_id=tool_call_id, name=name, output=output, success=True)
        except Exception as exc:
            return ToolResult(
                tool_call_id=tool_call_id,
                name=name,
                output="",
                success=False,
                error=str(exc),
            )


def build_default_registry() -> ToolRegistry:
    """Register built-in tools."""
    from app.tools.builtin import (
        AccountLookupTool,
        AppointmentLookupTool,
        AppointmentBookTool,
        CheckOperatingHoursTool,
        CreateSupportRequestTool,
        CRMAddNoteTool,
        CRMCreateContactTool,
        CRMLookupTool,
        CustomerLookupTool,
        ExceptionalFallbackTool,
        HttpBusinessActionTool,
        OrderLookupTool,
        RecordCallOutcomeTool,
        TransferCallTool,
        SendNotificationTool,
    )
    from app.tools.knowledge import KnowledgeSearchTool

    registry = ToolRegistry()
    registry.register(KnowledgeSearchTool())
    for tool_cls in (
        TransferCallTool,
        ExceptionalFallbackTool,
        AppointmentLookupTool,
        AppointmentBookTool,
        OrderLookupTool,
        CRMLookupTool,
        CRMCreateContactTool,
        CRMAddNoteTool,
        RecordCallOutcomeTool,
        CreateSupportRequestTool,
        CheckOperatingHoursTool,
        HttpBusinessActionTool,
        SendNotificationTool,
        CustomerLookupTool,
        AccountLookupTool,
    ):
        registry.register(tool_cls())
    return registry
