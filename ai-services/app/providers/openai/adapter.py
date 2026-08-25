"""OpenAI LLM provider adapter."""

import json
from collections.abc import AsyncGenerator
from typing import Any

from openai import AsyncOpenAI
from tenacity import retry, retry_if_not_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.protocols import (
    LLMCompletionOptions,
    LLMCompletionResult,
    LLMMessage,
    LLMProvider,
    StreamChunk,
    ToolCall,
)


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = api_key if api_key is not None else settings.OPENAI_API_KEY
        self._model = model or settings.OPENAI_MODEL
        self._embedding_model = settings.OPENAI_EMBEDDING_MODEL
        self._client: AsyncOpenAI | None = None

    @property
    def provider_name(self) -> str:
        return "openai"

    def is_configured(self) -> bool:
        return bool(self._api_key.strip())

    def _get_client(self) -> AsyncOpenAI:
        if not self.is_configured():
            raise ProviderNotConfiguredError("openai", "OPENAI_API_KEY is not configured")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self._api_key,
                timeout=settings.OPENAI_TIMEOUT_SECONDS,
                max_retries=settings.OPENAI_MAX_RETRIES,
            )
        return self._client

    def _to_openai_messages(self, messages: list[LLMMessage]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for msg in messages:
            entry: dict[str, Any] = {"role": msg.role}
            if msg.tool_calls:
                entry["content"] = msg.content or None
                entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments)
                            if not isinstance(tc.arguments, str)
                            else tc.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ]
            else:
                entry["content"] = msg.content
            if msg.name:
                entry["name"] = msg.name
            if msg.tool_call_id:
                entry["tool_call_id"] = msg.tool_call_id
            result.append(entry)
        return result

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_not_exception_type(ProviderNotConfiguredError),
    )
    async def complete(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> LLMCompletionResult:
        client = self._get_client()
        opts = options or LLMCompletionOptions()
        model = opts.model or self._model
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": self._to_openai_messages(messages),
        }
        if opts.temperature is not None:
            kwargs["temperature"] = opts.temperature
        if opts.max_tokens is not None:
            kwargs["max_tokens"] = opts.max_tokens
        if opts.tools:
            kwargs["tools"] = opts.tools
        if opts.response_format == "json_object":
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = await client.chat.completions.create(**kwargs)
        except Exception as exc:
            raise ProviderError("openai", str(exc)) from exc

        choice = response.choices[0]
        tool_calls: list[ToolCall] = []
        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                import json

                args = tc.function.arguments
                parsed = json.loads(args) if isinstance(args, str) else args
                tool_calls.append(
                    ToolCall(id=tc.id, name=tc.function.name, arguments=parsed if isinstance(parsed, dict) else {})
                )

        return LLMCompletionResult(
            content=choice.message.content or "",
            tool_calls=tool_calls,
            model=model,
            finish_reason=choice.finish_reason,
        )

    async def complete_stream(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        client = self._get_client()
        opts = options or LLMCompletionOptions()
        model = opts.model or self._model
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": self._to_openai_messages(messages),
            "stream": True,
        }
        if opts.temperature is not None:
            kwargs["temperature"] = opts.temperature
        if opts.max_tokens is not None:
            kwargs["max_tokens"] = opts.max_tokens

        try:
            stream = await client.chat.completions.create(**kwargs)
            async for event in stream:
                if event.choices and event.choices[0].delta.content:
                    yield StreamChunk(
                        content=event.choices[0].delta.content,
                        is_final=False,
                        chunk_type="text",
                    )
            yield StreamChunk(content="", is_final=True, chunk_type="text")
        except Exception as exc:
            raise ProviderError("openai", str(exc)) from exc

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_not_exception_type(ProviderNotConfiguredError),
    )
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        try:
            response = await client.embeddings.create(
                model=self._embedding_model,
                input=texts,
            )
        except Exception as exc:
            raise ProviderError("openai", str(exc)) from exc
        ordered = sorted(response.data, key=lambda item: item.index)
        return [list(item.embedding) for item in ordered]

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_not_exception_type(ProviderNotConfiguredError),
    )
    async def embed(self, text: str) -> list[float]:
        client = self._get_client()
        try:
            response = await client.embeddings.create(
                model=self._embedding_model,
                input=text,
            )
        except Exception as exc:
            raise ProviderError("openai", str(exc)) from exc
        return list(response.data[0].embedding)
