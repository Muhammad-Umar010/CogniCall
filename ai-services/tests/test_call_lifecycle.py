"""Call lifecycle client tests."""

from unittest.mock import AsyncMock, patch

import pytest

from app.clients.call_lifecycle import CallLifecycleClient


@pytest.mark.asyncio
async def test_append_transcript_posts_to_backend():
    client = CallLifecycleClient(base_url="http://backend:8000", api_key="secret")
    mock_response = AsyncMock()
    mock_response.status_code = 204
    mock_response.text = ""

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post.return_value = mock_response
        mock_client_cls.return_value = mock_client

        await client.append_transcript(
            tenant_id="tenant-1",
            call_id="call-1",
            speaker="caller",
            role="user",
            text="Hello",
        )

        mock_client.post.assert_called_once()
        args, kwargs = mock_client.post.call_args
        assert "/internal/calls/call-1/transcript" in args[0]
        assert kwargs["json"]["text"] == "Hello"


@pytest.mark.asyncio
async def test_emit_event_does_not_raise_on_http_error():
    client = CallLifecycleClient(base_url="http://backend:8000", api_key="secret")

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post.side_effect = Exception("connection refused")
        mock_client_cls.return_value = mock_client

        await client.emit_event(
            tenant_id="tenant-1",
            call_id="call-1",
            event_type="call.agent.thinking",
        )
