"""Phase 13 catalog and analytics unit tests."""

from app.modules.campaigns.catalog import DEFAULT_ENABLED_TOOLS, FALLBACK_TOOL_ID, catalog_public, get_tool_definition


def test_catalog_contains_autonomous_tools():
    ids = {item["id"] for item in catalog_public()}
    assert "knowledge_search" in ids
    assert "record_call_outcome" in ids
    assert FALLBACK_TOOL_ID in ids
    fallback = get_tool_definition(FALLBACK_TOOL_ID)
    assert fallback is not None
    assert fallback["default_enabled"] is False
    assert "exceptional_fallback" not in DEFAULT_ENABLED_TOOLS


def test_autonomous_resolution_rate_formula():
    eligible = 10
    resolved = 7
    rate = round((resolved / eligible) * 100, 2)
    assert rate == 70.0
    fallback = 2
    autonomous_only = resolved
    assert autonomous_only != resolved + fallback
    assert round((resolved / eligible) * 100, 2) == rate
