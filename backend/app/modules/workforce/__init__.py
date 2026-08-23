"""Workforce module — coordinated autonomous AI agents."""

from app.modules.workforce.capabilities import KNOWN_CAPABILITIES, detect_intent, normalize_capabilities
from app.modules.workforce.routing import route_conversation

__all__ = [
    "KNOWN_CAPABILITIES",
    "detect_intent",
    "normalize_capabilities",
    "route_conversation",
]
