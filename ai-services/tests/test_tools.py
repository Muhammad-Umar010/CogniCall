"""Tool registry tests."""

import pytest

from app.tools.base import ToolRegistry, build_default_registry


@pytest.mark.asyncio
async def test_default_registry_has_tools():
    registry = build_default_registry()
    tools = registry.list_tools()
    names = {t.name for t in tools}
    assert "knowledge_search" in names
    assert "transfer_call" in names
    assert len(tools) >= 6


@pytest.mark.asyncio
async def test_tool_execution_returns_honest_message():
    registry = build_default_registry()
    result = await registry.execute("transfer_call", {"reason": "escalation"}, "call-1")
    assert result.success is False
    assert "tenant" in (result.error or result.output or "").lower()


@pytest.mark.asyncio
async def test_unknown_tool_error():
    registry = ToolRegistry()
    result = await registry.execute("nonexistent", {}, "call-2")
    assert result.success is False
    assert "Unknown tool" in (result.error or "")
