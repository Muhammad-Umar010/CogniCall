"""In-memory circuit breaker with closed / open / half-open states."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


CLOSED = "closed"
OPEN = "open"
HALF_OPEN = "half_open"


@dataclass
class CircuitSnapshot:
    name: str
    state: str = CLOSED
    failures: int = 0
    successes: int = 0
    opened_at: float | None = None
    last_error: str | None = None
    last_failure_at: float | None = None
    last_success_at: float | None = None


@dataclass
class CircuitBreakerLogic:
    """Process-local circuit breaker. Persistence is handled by ReliabilityService."""

    failure_threshold: int = 5
    success_threshold: int = 2
    open_seconds: float = 30.0
    _circuits: dict[str, CircuitSnapshot] = field(default_factory=dict)

    def snapshot(self, name: str) -> CircuitSnapshot:
        return self._circuits.setdefault(name, CircuitSnapshot(name=name))

    def allow(self, name: str, *, now: float | None = None) -> bool:
        circuit = self.snapshot(name)
        clock = now if now is not None else time.monotonic()
        if circuit.state == CLOSED:
            return True
        if circuit.state == OPEN:
            if circuit.opened_at is None:
                return False
            if clock - circuit.opened_at >= self.open_seconds:
                circuit.state = HALF_OPEN
                circuit.successes = 0
                return True
            return False
        return True

    def record_success(self, name: str, *, now: float | None = None) -> CircuitSnapshot:
        circuit = self.snapshot(name)
        clock = now if now is not None else time.monotonic()
        circuit.last_success_at = clock
        circuit.last_error = None
        if circuit.state == HALF_OPEN:
            circuit.successes += 1
            if circuit.successes >= self.success_threshold:
                circuit.state = CLOSED
                circuit.failures = 0
                circuit.successes = 0
                circuit.opened_at = None
        else:
            circuit.failures = 0
            circuit.state = CLOSED
        return circuit

    def record_failure(self, name: str, error: str | None = None, *, now: float | None = None) -> CircuitSnapshot:
        circuit = self.snapshot(name)
        clock = now if now is not None else time.monotonic()
        circuit.failures += 1
        circuit.last_error = (error or "")[:500] or None
        circuit.last_failure_at = clock
        if circuit.state == HALF_OPEN or circuit.failures >= self.failure_threshold:
            circuit.state = OPEN
            circuit.opened_at = clock
            circuit.successes = 0
        return circuit

    def all_snapshots(self) -> list[CircuitSnapshot]:
        return list(self._circuits.values())
