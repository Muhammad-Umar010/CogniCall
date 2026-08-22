"""Deepgram live streaming STT session."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode

import websockets

from app.core.config import settings
from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.protocols import LiveSTTSession


class DeepgramLiveTranscriber(LiveSTTSession):
    """Streams audio to Deepgram live API and yields partial/final transcripts."""

    DEEPGRAM_WS_URL = "wss://api.deepgram.com/v1/listen"

    def __init__(self, *, language: str = "en", content_type: str = "audio/webm") -> None:
        self._api_key = settings.DEEPGRAM_API_KEY
        self._model = settings.DEEPGRAM_MODEL
        self._language = language
        self._content_type = content_type
        self._ws: Any = None
        self._receiver_task: asyncio.Task | None = None
        self._queue: asyncio.Queue[tuple[str, bool]] = asyncio.Queue()

    def _encoding_params(self) -> dict[str, str]:
        if "mulaw" in self._content_type:
            return {"encoding": "mulaw", "sample_rate": "8000"}
        if "pcm" in self._content_type or "linear" in self._content_type:
            return {"encoding": "linear16"}
        return {}

    def is_configured(self) -> bool:
        return bool(self._api_key.strip())

    async def start(self) -> None:
        if not self.is_configured():
            raise ProviderNotConfiguredError("deepgram", "DEEPGRAM_API_KEY is not configured")
        params: dict[str, str | None] = {
            "model": self._model,
            "language": self._language,
            "punctuate": "true",
            "interim_results": "true",
            **self._encoding_params(),
        }
        query = urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{self.DEEPGRAM_WS_URL}?{query}"
        headers = {"Authorization": f"Token {self._api_key}"}
        try:
            self._ws = await websockets.connect(url, additional_headers=headers)
        except Exception as exc:
            raise ProviderError("deepgram", f"Live connection failed: {exc}") from exc
        self._receiver_task = asyncio.create_task(self._receive_loop())

    async def _receive_loop(self) -> None:
        assert self._ws is not None
        try:
            async for message in self._ws:
                payload = json.loads(message)
                channel = payload.get("channel", {})
                alt = channel.get("alternatives", [{}])[0]
                text = (alt.get("transcript") or "").strip()
                if not text:
                    continue
                is_final = payload.get("is_final", False) or payload.get("speech_final", False)
                await self._queue.put((text, is_final))
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    async def send_audio(self, chunk: bytes) -> None:
        if self._ws is None:
            raise ProviderError("deepgram", "Live session not started")
        await self._ws.send(chunk)

    async def flush(self) -> None:
        if self._ws is not None:
            await self._ws.send(json.dumps({"type": "CloseStream"}))

    async def events(self) -> AsyncIterator[tuple[str, bool]]:
        while True:
            try:
                text, is_final = await asyncio.wait_for(self._queue.get(), timeout=0.1)
                yield text, is_final
            except asyncio.TimeoutError:
                if self._receiver_task and self._receiver_task.done():
                    break
                continue

    async def close(self) -> None:
        if self._receiver_task:
            self._receiver_task.cancel()
            try:
                await self._receiver_task
            except asyncio.CancelledError:
                pass
        if self._ws:
            await self._ws.close()
            self._ws = None
