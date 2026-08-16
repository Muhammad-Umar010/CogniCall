"""Application event bus for domain events."""

from typing import Any, Callable, Coroutine

EventHandler = Callable[[dict[str, Any]], Coroutine[Any, Any, None]]


class EventBus:
    """Simple in-process event bus. Future: Redis pub/sub for distributed events."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = {}

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        for handler in self._handlers.get(event_type, []):
            await handler(payload)


event_bus = EventBus()

# Domain event types
CALL_STARTED = "call.started"
CALL_COMPLETED = "call.completed"
CALL_FAILED = "call.failed"
AGENT_DEPLOYED = "agent.deployed"
HANDOFF_REQUESTED = "handoff.requested"
SUBSCRIPTION_CHANGED = "subscription.changed"
