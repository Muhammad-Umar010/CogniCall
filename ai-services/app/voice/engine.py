"""Realtime voice session engine — STT → AgentService → TTS with barge-in."""

from __future__ import annotations

import asyncio
import base64
import logging
import time
import uuid
from typing import Any, Awaitable, Callable

from app.clients.backend import BackendClient
from app.clients.call_lifecycle import CallLifecycleClient
from app.core.config import settings
from app.core.exceptions import (
    AIServiceError,
    ProviderNotConfiguredError,
    UnauthorizedError,
    ValidationError,
)
from app.providers.deepgram.live import DeepgramLiveTranscriber
from app.providers.factory import get_llm_provider, get_stt_provider, get_tts_provider
from app.services.agent_service import AgentService
from app.services.conversation import ConversationStore
from app.voice import protocol as P
from app.voice.schemas import SessionStartPayload, VoiceErrorPayload, ws_message
from app.voice.session_registry import VoiceSessionRecord, VoiceSessionRegistry

logger = logging.getLogger(__name__)

SendFn = Callable[[dict[str, Any]], Awaitable[None]]


class RealtimeVoiceEngine:
    """Orchestrates a single authenticated voice WebSocket session."""

    def __init__(
        self,
        *,
        tenant_id: str,
        user_id: str,
        send: SendFn,
        agent_service: AgentService | None = None,
        conversation_store: ConversationStore | None = None,
        session_registry: VoiceSessionRegistry | None = None,
        backend_client: BackendClient | None = None,
        call_lifecycle: CallLifecycleClient | None = None,
    ) -> None:
        self._tenant_id = tenant_id
        self._user_id = user_id
        self._send = send
        self._agent = agent_service or AgentService()
        self._conversations = conversation_store or ConversationStore()
        self._registry = session_registry or VoiceSessionRegistry()
        self._backend = backend_client or BackendClient()
        self._call_lifecycle = call_lifecycle or CallLifecycleClient()
        self._stt = get_stt_provider()
        self._tts = get_tts_provider()
        self._llm = get_llm_provider()

        self._session_id: str | None = None
        self._conversation_id: str | None = None
        self._agent_id: str | None = None
        self._call_id: str | None = None
        self._voice_id: str | None = None
        self._enable_tools = False
        self._authorized_tools: list[str] | None = None
        self._knowledge_document_ids: list[str] | None = None
        self._campaign_id: str | None = None
        self._fallback_enabled = False
        self._content_type = "audio/webm"
        self._tts_output_format: str | None = None
        self._use_live_stt = False
        self._live_final_text: str | None = None
        self._transcript_sequence = 0

        self._audio_buffer = bytearray()
        self._live_stt: DeepgramLiveTranscriber | None = None
        self._stt_task: asyncio.Task | None = None
        self._turn_task: asyncio.Task | None = None
        self._tts_cancel = asyncio.Event()
        self._closed = False
        self._finalized = False
        self._metrics: dict[str, float] = {}

    @property
    def session_id(self) -> str | None:
        return self._session_id

    @property
    def metrics(self) -> dict[str, float]:
        return dict(self._metrics)

    def _missing_providers(self) -> list[str]:
        missing: list[str] = []
        if not self._llm.is_configured():
            missing.append("OPENAI_API_KEY")
        if not self._stt.is_configured():
            missing.append("DEEPGRAM_API_KEY")
        if not self._tts.is_configured():
            missing.append("ELEVENLABS_API_KEY")
        return missing

    async def _emit_error(self, code: str, message: str, provider: str | None = None) -> None:
        payload = VoiceErrorPayload(code=code, message=message, provider=provider)
        await self._send(ws_message(P.ERROR, **payload.model_dump()))

    async def start_session(self, payload: SessionStartPayload) -> None:
        t0 = time.monotonic()
        try:
            agent_info = await self._backend.verify_agent(
                tenant_id=self._tenant_id,
                agent_id=payload.agent_id,
            )
        except UnauthorizedError as exc:
            await self._emit_error("UNAUTHORIZED", exc.message)
            return
        except ValidationError as exc:
            await self._emit_error("VALIDATION_ERROR", exc.message)
            return

        self._agent_id = payload.agent_id
        self._call_id = payload.call_id
        self._voice_id = payload.voice_id or agent_info.get("voice_id")
        self._enable_tools = payload.enable_tools
        self._authorized_tools = agent_info.get("authorized_tools")
        self._knowledge_document_ids = agent_info.get("knowledge_document_ids")
        self._campaign_id = agent_info.get("campaign_id")
        self._fallback_enabled = bool(agent_info.get("fallback_enabled"))
        self._guardrails = agent_info.get("guardrails") or {}
        self._max_tool_calls = int(agent_info.get("max_tool_calls") or self._guardrails.get("max_tool_calls") or 5)
        self._content_type = payload.content_type
        self._tts_output_format = payload.tts_output_format
        system_prompt = payload.system_prompt or agent_info.get("system_prompt") or ""

        meta = await self._conversations.create(
            agent_id=self._agent_id,
            call_id=payload.call_id,
            tenant_id=self._tenant_id,
            system_prompt=system_prompt,
            voice_id=self._voice_id,
            campaign_id=self._campaign_id,
            authorized_tools=self._authorized_tools,
            knowledge_document_ids=self._knowledge_document_ids,
            fallback_enabled=self._fallback_enabled,
        )
        self._conversation_id = meta.conversation_id
        self._session_id = str(uuid.uuid4())

        if self._call_id and self._conversation_id:
            await self._call_lifecycle.link_conversation(
                tenant_id=self._tenant_id,
                call_id=self._call_id,
                conversation_id=self._conversation_id,
            )
            await self._call_lifecycle.emit_event(
                tenant_id=self._tenant_id,
                call_id=self._call_id,
                event_type="call.agent.connected",
                payload={"agent_id": self._agent_id, "conversation_id": self._conversation_id},
            )

        await self._registry.register(
            VoiceSessionRecord(
                session_id=self._session_id,
                tenant_id=self._tenant_id,
                user_id=self._user_id,
                agent_id=self._agent_id,
            ),
            ttl_seconds=settings.VOICE_SESSION_TTL_SECONDS,
        )

        missing = self._missing_providers()
        status = "ready" if not missing else "pending_configuration"
        await self._send(
            ws_message(
                P.SESSION_STARTED,
                session_id=self._session_id,
                conversation_id=self._conversation_id,
                status=status,
                configuration_required=missing or None,
            )
        )
        self._metrics["session_start_ms"] = (time.monotonic() - t0) * 1000

    async def handle_audio_input(self, data_b64: str) -> None:
        if not self._session_id:
            await self._emit_error("NO_SESSION", "Send session.start before audio.input")
            return
        try:
            chunk = base64.b64decode(data_b64)
        except Exception:
            await self._emit_error("VALIDATION_ERROR", "Invalid base64 audio payload")
            return
        if not chunk:
            await self._emit_error("VALIDATION_ERROR", "Empty audio chunk")
            return

        self._audio_buffer.extend(chunk)

        if self._stt.provider_name == "deepgram" and self._stt.is_configured() and self._live_stt is None:
            await self._start_live_stt()
            self._use_live_stt = True
        if self._live_stt:
            await self._live_stt.send_audio(chunk)

    async def _start_live_stt(self) -> None:
        self._live_stt = DeepgramLiveTranscriber(content_type=self._content_type)
        await self._live_stt.start()
        self._stt_task = asyncio.create_task(self._forward_stt_events())

    async def _forward_stt_events(self) -> None:
        if not self._live_stt:
            return
        try:
            async for text, is_final in self._live_stt.events():
                if self._closed:
                    break
                if is_final:
                    self._live_final_text = text
                    await self._send(ws_message(P.TRANSCRIPT_FINAL, text=text))
                    if self._call_id:
                        await self._persist_transcript(speaker="caller", role="user", text=text, is_final=True)
                    if "first_transcript_ms" not in self._metrics:
                        self._metrics["first_transcript_ms"] = time.monotonic() * 1000
                else:
                    await self._send(ws_message(P.TRANSCRIPT_PARTIAL, text=text))
                    if self._call_id:
                        await self._call_lifecycle.emit_event(
                            tenant_id=self._tenant_id,
                            call_id=self._call_id,
                            event_type="call.transcript.partial",
                            payload={"speaker": "caller", "text": text},
                            dedup_key=f"partial:{self._session_id}:{hash(text) % 100000}",
                        )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("STT event forward failed: %s", exc)

    async def _persist_transcript(
        self, *, speaker: str, role: str, text: str, is_final: bool = True
    ) -> None:
        if not self._call_id or not text.strip():
            return
        seq = self._transcript_sequence
        if is_final:
            self._transcript_sequence += 1
        await self._call_lifecycle.append_transcript(
            tenant_id=self._tenant_id,
            call_id=self._call_id,
            speaker=speaker,
            role=role,
            text=text.strip(),
            sequence=seq if is_final else None,
            is_final=is_final,
            dedup_key=f"{self._session_id}:{seq}:{role}" if is_final else None,
        )

    async def _emit_call_event(self, event_type: str, payload: dict | None = None) -> None:
        if not self._call_id:
            return
        await self._call_lifecycle.emit_event(
            tenant_id=self._tenant_id,
            call_id=self._call_id,
            event_type=event_type,
            payload=payload,
        )

    async def _finalize_call_once(
        self,
        *,
        status: str = "completed",
        failure_reason: str | None = None,
    ) -> None:
        if self._finalized or not self._call_id:
            return
        self._finalized = True
        await self._call_lifecycle.finalize_call(
            tenant_id=self._tenant_id,
            call_id=self._call_id,
            conversation_id=self._conversation_id,
            status=status,
            failure_reason=failure_reason,
        )

    async def handle_audio_end(self) -> None:
        if not self._session_id or not self._conversation_id:
            await self._emit_error("NO_SESSION", "No active session")
            return
        if self._turn_task and not self._turn_task.done():
            await self.handle_barge_in()
        self._turn_task = asyncio.create_task(self._run_turn_with_timeout())

    async def _run_turn_with_timeout(self) -> None:
        try:
            await asyncio.wait_for(
                self._process_turn(),
                timeout=settings.VOICE_TURN_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            await self._emit_error("TURN_TIMEOUT", "Voice turn exceeded time limit")
            if self._call_id:
                await self._emit_call_event("call.error", {"code": "TURN_TIMEOUT"})

    async def handle_barge_in(self, *, send_ack: bool = True) -> None:
        self._tts_cancel.set()
        if self._turn_task and not self._turn_task.done():
            self._turn_task.cancel()
            try:
                await self._turn_task
            except asyncio.CancelledError:
                pass
        self._turn_task = None
        self._tts_cancel = asyncio.Event()
        self._audio_buffer.clear()
        self._live_final_text = None
        await self._stop_live_stt()
        if send_ack:
            await self._send(ws_message("barge_in.ack", session_id=self._session_id))

    async def _process_turn(self) -> None:
        t_turn = time.monotonic()
        self._tts_cancel.clear()
        audio = bytes(self._audio_buffer)
        self._audio_buffer.clear()
        live_final = self._live_final_text
        self._live_final_text = None

        try:
            if not self._stt.is_configured():
                raise ProviderNotConfiguredError("deepgram", "DEEPGRAM_API_KEY is not configured")
            if not self._llm.is_configured():
                raise ProviderNotConfiguredError("openai", "OPENAI_API_KEY is not configured")
            if not self._tts.is_configured():
                raise ProviderNotConfiguredError("elevenlabs", "ELEVENLABS_API_KEY is not configured")

            transcript = (live_final or "").strip()
            if self._live_stt:
                await self._live_stt.flush()
                await asyncio.sleep(0.2)
                if live_final:
                    transcript = live_final.strip()
            if not transcript and audio and not self._use_live_stt:
                result = await self._stt.transcribe(audio, content_type=self._content_type)
                transcript = (result.text or "").strip()
            elif not transcript and audio and self._use_live_stt:
                result = await self._stt.transcribe(audio, content_type=self._content_type)
                transcript = (result.text or "").strip()

            await self._stop_live_stt()
            self._use_live_stt = False

            if not transcript:
                await self._send(ws_message(P.RESPONSE_END, conversation_id=self._conversation_id))
                return

            if not live_final:
                await self._send(ws_message(P.TRANSCRIPT_FINAL, text=transcript))
                await self._persist_transcript(speaker="caller", role="user", text=transcript)
            if "first_transcript_ms" not in self._metrics:
                self._metrics["first_transcript_ms"] = (time.monotonic() - t_turn) * 1000

            await self._emit_call_event("call.agent.thinking", {"agent_id": self._agent_id})
            await self._send(ws_message(P.RESPONSE_START, conversation_id=self._conversation_id))
            t_llm = time.monotonic()
            response_text = ""

            async for event in self._agent.execute_turn_stream(
                user_message=transcript,
                conversation_id=self._conversation_id,
                agent_id=self._agent_id,
                call_id=self._call_id,
                tenant_id=self._tenant_id,
                enable_tools=self._enable_tools,
                voice_id=self._voice_id,
                authorized_tools=self._authorized_tools,
                knowledge_document_ids=self._knowledge_document_ids,
                campaign_id=self._campaign_id,
                fallback_enabled=self._fallback_enabled,
                max_tool_rounds=getattr(self, "_max_tool_calls", 5),
            ):
                if self._tts_cancel.is_set():
                    break
                if event["type"] == "text_delta":
                    if "first_llm_token_ms" not in self._metrics:
                        self._metrics["first_llm_token_ms"] = (time.monotonic() - t_llm) * 1000
                    response_text += event["delta"]
                    await self._send(ws_message(P.RESPONSE_TEXT_DELTA, delta=event["delta"]))
                elif event["type"] == "tool_start":
                    await self._emit_call_event(
                        "call.tool.started",
                        {"name": event["name"], "tool_call_id": event["tool_call_id"]},
                    )
                    await self._send(
                        ws_message(P.TOOL_START, name=event["name"], tool_call_id=event["tool_call_id"])
                    )
                elif event["type"] == "tool_result":
                    await self._emit_call_event(
                        "call.tool.completed",
                        {
                            "name": event["name"],
                            "tool_call_id": event["tool_call_id"],
                            "error": event.get("error"),
                        },
                    )
                    await self._send(
                        ws_message(
                            P.TOOL_RESULT,
                            name=event["name"],
                            tool_call_id=event["tool_call_id"],
                            output=event.get("output"),
                            error=event.get("error"),
                        )
                    )
                elif event["type"] == "complete":
                    response_text = event.get("content") or response_text

            if self._tts_cancel.is_set() or not response_text.strip():
                await self._send(ws_message(P.RESPONSE_END, conversation_id=self._conversation_id))
                return

            await self._persist_transcript(speaker="assistant", role="assistant", text=response_text)
            await self._emit_call_event("call.agent.response", {"text_length": len(response_text)})

            t_tts = time.monotonic()
            await self._emit_call_event("call.audio.started", {})
            tts_content_type = "audio/basic" if self._tts_output_format == "ulaw_8000" else "audio/mpeg"
            async for chunk in self._tts.synthesize_stream(
                response_text,
                voice_id=self._voice_id,
                output_format=self._tts_output_format,
            ):
                if self._tts_cancel.is_set():
                    break
                if chunk.chunk_type == "audio" and chunk.content:
                    if "first_audio_chunk_ms" not in self._metrics:
                        self._metrics["first_audio_chunk_ms"] = (time.monotonic() - t_tts) * 1000
                    audio_b64 = base64.b64encode(bytes(chunk.content)).decode("ascii")
                    await self._send(
                        ws_message(
                            P.AUDIO_OUTPUT,
                            data=audio_b64,
                            content_type=tts_content_type,
                            is_final=chunk.is_final,
                        )
                    )

            await self._emit_call_event("call.audio.completed", {})
            self._metrics["total_response_ms"] = (time.monotonic() - t_turn) * 1000
            await self._send(ws_message(P.RESPONSE_END, conversation_id=self._conversation_id))

        except asyncio.CancelledError:
            raise
        except ProviderNotConfiguredError as exc:
            await self._emit_error(exc.code, exc.message, exc.provider)
        except AIServiceError as exc:
            await self._emit_error(exc.code, exc.message)
        except Exception as exc:
            logger.exception("Voice turn failed")
            await self._emit_error("VOICE_ERROR", str(exc))
        finally:
            self._turn_task = None

    async def end_session(self) -> None:
        if self._turn_task and not self._turn_task.done():
            self._turn_task.cancel()
            try:
                await self._turn_task
            except asyncio.CancelledError:
                pass
        await self._stop_live_stt()
        if self._call_id:
            await self._call_lifecycle.emit_event(
                tenant_id=self._tenant_id,
                call_id=self._call_id,
                event_type="call.media.ended",
                payload={"session_id": self._session_id},
            )
            await self._finalize_call_once(status="completed")
        if self._conversation_id:
            try:
                await self._conversations.delete(self._conversation_id)
            except Exception:
                logger.debug("Conversation cleanup skipped conversation_id=%s", self._conversation_id)
        if self._session_id:
            await self._registry.delete(self._session_id)
        await self._send(ws_message(P.SESSION_ENDED, session_id=self._session_id))
        self._closed = True

    async def _stop_live_stt(self) -> None:
        if self._stt_task:
            self._stt_task.cancel()
            try:
                await self._stt_task
            except asyncio.CancelledError:
                pass
            self._stt_task = None
        if self._live_stt:
            await self._live_stt.close()
            self._live_stt = None

    async def cleanup(self) -> None:
        if self._closed:
            return
        await self.handle_barge_in(send_ack=False)
        if self._call_id and not self._finalized:
            await self._finalize_call_once(status="completed")
        if self._session_id:
            await self._registry.delete(self._session_id)
        self._closed = True

    async def verify_session_access(self, session_id: str) -> None:
        await self._registry.verify_owner(session_id, self._tenant_id)
