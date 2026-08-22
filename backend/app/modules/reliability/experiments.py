"""Deterministic campaign experiment assignment. Foundational, not marketing A/B."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID


def assign_experiment_variant(
    *,
    campaign_id: UUID,
    contact_id: UUID | None,
    call_id: UUID | None,
    experiment_config: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Assign a variant using a stable hash of campaign + contact/call.

    Config shape:
      {"enabled": true, "variants": [{"name": "A", "agent_version": 1, "weight": 50}, ...]}
    Weights are percentages that should sum to 100. Returns None when disabled/invalid.
    """
    if not experiment_config or not experiment_config.get("enabled"):
        return None
    variants = experiment_config.get("variants") or []
    if not isinstance(variants, list) or len(variants) < 2:
        return None
    seed = f"{campaign_id}:{contact_id or call_id or campaign_id}"
    bucket = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % 100
    cursor = 0
    for variant in variants:
        if not isinstance(variant, dict) or not variant.get("name"):
            continue
        weight = int(variant.get("weight") or 0)
        cursor += max(0, weight)
        if bucket < cursor:
            return {
                "name": str(variant["name"]),
                "agent_version": variant.get("agent_version"),
                "bucket": bucket,
            }
    last = next((item for item in reversed(variants) if isinstance(item, dict) and item.get("name")), None)
    if last is None:
        return None
    return {"name": str(last["name"]), "agent_version": last.get("agent_version"), "bucket": bucket}
