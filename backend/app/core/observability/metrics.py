"""Fail-open process metrics. Counters never include customer content."""

from __future__ import annotations

from collections import defaultdict

from app.core.redis.client import get_redis

METRIC_PREFIX = "cognicall:metrics:"

KNOWN_METRICS = (
    "calls_started",
    "calls_completed",
    "calls_failed",
    "no_answer_calls",
    "voicemail_calls",
    "call_duration_ms_sum",
    "call_duration_count",
    "voice_session_failures",
    "stt_failures",
    "tts_failures",
    "llm_failures",
    "barge_ins",
    "tool_failures",
    "campaign_calls_queued",
    "campaign_calls_started",
    "campaign_calls_completed",
    "campaign_calls_failed",
    "campaign_retries",
    "campaign_concurrency",
    "llm_requests",
    "llm_latency_ms_sum",
    "stt_requests",
    "tts_requests",
    "tool_executions",
    "rag_requests",
    "workflows_created",
    "workflows_completed",
    "workflows_failed",
    "workflows_retried",
    "workflows_recovered",
    "workflow_duration_ms_sum",
    "workflow_duration_count",
)

_local: dict[str, int] = defaultdict(int)


def _redis_key(name: str) -> str:
    return f"{METRIC_PREFIX}{name}"


async def increment(name: str, amount: int = 1) -> None:
    if amount == 0:
        return
    _local[name] += amount
    try:
        redis = await get_redis()
        await redis.incrby(_redis_key(name), amount)
    except Exception:
        return


async def observe_ms(sum_name: str, count_name: str, duration_ms: int) -> None:
    await increment(sum_name, max(0, duration_ms))
    await increment(count_name, 1)


async def snapshot() -> dict[str, int]:
    values = {name: int(_local.get(name, 0)) for name in KNOWN_METRICS}
    try:
        redis = await get_redis()
        for name in KNOWN_METRICS:
            raw = await redis.get(_redis_key(name))
            if raw is not None:
                values[name] = int(raw)
    except Exception:
        pass
    duration_count = values.get("call_duration_count") or 0
    values["average_call_duration_ms"] = (
        int(values.get("call_duration_ms_sum", 0) / duration_count) if duration_count else 0
    )
    workflow_count = values.get("workflow_duration_count") or 0
    values["average_workflow_duration_ms"] = (
        int(values.get("workflow_duration_ms_sum", 0) / workflow_count) if workflow_count else 0
    )
    return values


def prometheus_text(values: dict[str, int]) -> str:
    lines = ["# HELP cognicall_process_metrics CogniCall operational counters", "# TYPE cognicall_process_metrics counter"]
    for name, value in sorted(values.items()):
        lines.append(f"cognicall_{name} {int(value)}")
    return "\n".join(lines) + "\n"
