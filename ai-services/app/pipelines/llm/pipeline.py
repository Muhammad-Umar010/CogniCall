"""LLM conversation pipeline."""

from app.providers.factory import get_llm_provider
from app.providers.protocols import LLMCompletionOptions, LLMMessage


class LLMPipeline:
    def __init__(self) -> None:
        self._llm = get_llm_provider()

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict] | None = None,
    ) -> dict:
        llm_messages = [LLMMessage(role=m["role"], content=m["content"]) for m in messages]
        options = LLMCompletionOptions(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            tools=tools,
        )
        result = await self._llm.complete(llm_messages, options)
        return {
            "content": result.content,
            "tool_calls": [
                {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                for tc in result.tool_calls
            ]
            if result.tool_calls
            else None,
            "model": result.model,
            "finish_reason": result.finish_reason,
        }
