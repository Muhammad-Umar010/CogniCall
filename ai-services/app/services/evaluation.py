"""Practice Lab evaluation — real LLM scoring, never fake results."""

from __future__ import annotations

import json
from typing import Any

from app.core.exceptions import ProviderNotConfiguredError
from app.providers.factory import get_llm_provider
from app.providers.protocols import LLMCompletionOptions, LLMMessage

EVAL_PROMPT = """You are evaluating an AI voice agent practice session.
Score only from the transcript. Do not invent events that are not present.
Return JSON with keys:
- overall_score: number 0-100
- dimensions: object with knowledge_use, tool_use, resolution_quality, conversation_quality, policy_adherence (each 0-100)
- summary: short evidence-based summary
If the transcript is empty, overall_score must be null and summary must say evaluation is not possible.
"""


class PracticeEvaluationService:
    async def evaluate(self, *, transcript: list[dict[str, Any]], agent_id: str | None = None) -> dict[str, Any]:
        llm = get_llm_provider()
        if not llm.is_configured():
            raise ProviderNotConfiguredError("openai", "OPENAI_API_KEY is not configured")
        rendered = "\n".join(
            f"{item.get('role', 'user')}: {item.get('content', '')}" for item in transcript
        )
        messages = [
            LLMMessage(role="system", content=EVAL_PROMPT),
            LLMMessage(role="user", content=rendered or "(empty transcript)"),
        ]
        result = await llm.complete(
            messages,
            LLMCompletionOptions(temperature=0, max_tokens=800),
        )
        parsed: dict[str, Any]
        try:
            raw = result.content.strip()
            if raw.startswith("```"):
                raw = raw.strip("`")
                if raw.startswith("json"):
                    raw = raw[4:]
            parsed = json.loads(raw)
        except Exception:
            return {
                "status": "completed",
                "overall_score": None,
                "dimensions": None,
                "summary": result.content,
                "model_provider": llm.provider_name,
                "error_message": "Model did not return valid JSON; raw summary stored.",
            }
        return {
            "status": "completed",
            "overall_score": parsed.get("overall_score"),
            "dimensions": parsed.get("dimensions"),
            "summary": parsed.get("summary"),
            "model_provider": llm.provider_name,
            "error_message": None,
        }
