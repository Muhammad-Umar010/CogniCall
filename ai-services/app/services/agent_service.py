"""Agent execution service — orchestrates LLM, tools, and conversation state."""

from collections.abc import AsyncGenerator
from dataclasses import asdict

from app.core.exceptions import ProviderNotConfiguredError, ValidationError
from app.providers.factory import get_llm_provider
from app.providers.protocols import LLMCompletionOptions, LLMMessage, ToolCall
from app.services.conversation import ConversationStore
from app.tools.base import ToolRegistry, build_default_registry


class AgentService:
    """Executes agent turns using configured LLM provider and tool registry."""

    def __init__(
        self,
        conversation_store: ConversationStore | None = None,
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        self._conversations = conversation_store or ConversationStore()
        self._tools = tool_registry or build_default_registry()
        self._llm = get_llm_provider()

    async def execute_turn(
        self,
        *,
        user_message: str,
        conversation_id: str | None = None,
        agent_id: str | None = None,
        call_id: str | None = None,
        tenant_id: str | None = None,
        system_prompt: str = "",
        voice_id: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        enable_tools: bool = False,
    ) -> dict:
        if not user_message.strip():
            raise ValidationError("user_message is required")

        if conversation_id:
            meta = await self._conversations.get_metadata(conversation_id)
            messages = await self._conversations.get_messages(conversation_id)
        else:
            meta = await self._conversations.create(
                agent_id=agent_id,
                call_id=call_id,
                tenant_id=tenant_id,
                system_prompt=system_prompt,
                voice_id=voice_id,
            )
            conversation_id = meta.conversation_id
            messages = await self._conversations.get_messages(conversation_id)

        user_msg = LLMMessage(role="user", content=user_message)
        await self._conversations.append_message(conversation_id, user_msg)
        messages.append(user_msg)

        options = LLMCompletionOptions(
            model=model,
            temperature=temperature,
            tools=self._tools.openai_tools() if enable_tools else None,
        )
        result = await self._llm.complete(messages, options)

        # Handle tool calls iteratively (single round for now)
        tool_results: list[dict] = []
        tool_context = {"tenant_id": tenant_id, "agent_id": agent_id, "call_id": call_id}
        if result.tool_calls and enable_tools:
            for tc in result.tool_calls:
                tr = await self._tools.execute(
                    tc.name, tc.arguments, tc.id, context=tool_context
                )
                tool_results.append(asdict(tr))
                tool_msg = LLMMessage(
                    role="tool",
                    content=tr.output or tr.error or "",
                    tool_call_id=tc.id,
                )
                await self._conversations.append_message(conversation_id, tool_msg)
                messages.append(tool_msg)

            # Second LLM call with tool results
            result = await self._llm.complete(messages, LLMCompletionOptions(model=model, temperature=temperature))

        assistant_msg = LLMMessage(role="assistant", content=result.content)
        await self._conversations.append_message(conversation_id, assistant_msg)

        return {
            "conversation_id": conversation_id,
            "content": result.content,
            "model": result.model,
            "finish_reason": result.finish_reason,
            "tool_calls": [self._tool_call_dict(tc) for tc in result.tool_calls] if result.tool_calls else None,
            "tool_results": tool_results or None,
        }

    async def execute_turn_stream(
        self,
        *,
        user_message: str,
        conversation_id: str | None = None,
        agent_id: str | None = None,
        call_id: str | None = None,
        tenant_id: str | None = None,
        system_prompt: str = "",
        voice_id: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        enable_tools: bool = False,
    ) -> AsyncGenerator[dict, None]:
        """Stream agent turn events: text_delta, tool_start, tool_result, complete."""
        if not user_message.strip():
            raise ValidationError("user_message is required")
        if not self._llm.is_configured():
            raise ProviderNotConfiguredError("openai", "OPENAI_API_KEY is not configured")

        if conversation_id:
            meta = await self._conversations.get_metadata(conversation_id)
            messages = await self._conversations.get_messages(conversation_id)
        else:
            meta = await self._conversations.create(
                agent_id=agent_id,
                call_id=call_id,
                tenant_id=tenant_id,
                system_prompt=system_prompt,
                voice_id=voice_id,
            )
            conversation_id = meta.conversation_id
            messages = await self._conversations.get_messages(conversation_id)

        user_msg = LLMMessage(role="user", content=user_message)
        await self._conversations.append_message(conversation_id, user_msg)
        messages.append(user_msg)

        tool_context = {"tenant_id": tenant_id, "agent_id": agent_id, "call_id": call_id}
        options = LLMCompletionOptions(
            model=model,
            temperature=temperature,
            tools=self._tools.openai_tools() if enable_tools else None,
        )

        if enable_tools and options.tools:
            result = await self._llm.complete(messages, options)
            if result.tool_calls:
                for tc in result.tool_calls:
                    yield {"type": "tool_start", "name": tc.name, "tool_call_id": tc.id}
                    tr = await self._tools.execute(
                        tc.name, tc.arguments, tc.id, context=tool_context
                    )
                    yield {
                        "type": "tool_result",
                        "name": tc.name,
                        "tool_call_id": tc.id,
                        "output": tr.output,
                        "error": tr.error,
                    }
                    tool_msg = LLMMessage(
                        role="tool",
                        content=tr.output or tr.error or "",
                        tool_call_id=tc.id,
                    )
                    await self._conversations.append_message(conversation_id, tool_msg)
                    messages.append(tool_msg)
                options = LLMCompletionOptions(model=model, temperature=temperature)

        full_content = ""
        async for chunk in self._llm.complete_stream(messages, options):
            if chunk.chunk_type == "text" and chunk.content and not chunk.is_final:
                text = str(chunk.content)
                full_content += text
                yield {"type": "text_delta", "delta": text}
            elif chunk.is_final and chunk.content and not full_content:
                full_content = str(chunk.content)

        assistant_msg = LLMMessage(role="assistant", content=full_content)
        await self._conversations.append_message(conversation_id, assistant_msg)
        yield {
            "type": "complete",
            "conversation_id": conversation_id,
            "content": full_content,
        }

    @staticmethod
    def _tool_call_dict(tc: ToolCall) -> dict:
        return {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
