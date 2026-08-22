"""Process-local circuit breaker for AI provider/tool dependencies."""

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


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    success_threshold: int = 2
    open_seconds: float = 30.0
    _circuits: dict[str, CircuitSnapshot] = field(default_factory=dict)

    def snapshot(self, name: str) -> CircuitSnapshot:
        return self._circuits.setdefault(name, CircuitSnapshot(name=name))

    def allow(self, name: str) -> bool:
        circuit = self.snapshot(name)
        now = time.monotonic()
        if circuit.state == CLOSED:
            return True
        if circuit.state == OPEN:
            if circuit.opened_at is not None and now - circuit.opened_at >= self.open_seconds:
                circuit.state = HALF_OPEN
                circuit.successes = 0
                return True
            return False
        return True

    def record_success(self, name: str) -> CircuitSnapshot:
        circuit = self.snapshot(name)
        if circuit.state == HALF_OPEN:
            circuit.successes += 1
            if circuit.successes >= self.success_threshold:
                circuit.state = CLOSED
                circuit.failures = 0
                circuit.opened_at = None
        else:
            circuit.failures = 0
            circuit.state = CLOSED
        circuit.last_error = None
        return circuit

    def record_failure(self, name: str, error: str | None = None) -> CircuitSnapshot:
        circuit = self.snapshot(name)
        circuit.failures += 1
        circuit.last_error = error
        if circuit.state == HALF_OPEN or circuit.failures >= self.failure_threshold:
            circuit.state = OPEN
            circuit.opened_at = time.monotonic()
        return circuit

    def all(self) -> list[CircuitSnapshot]:
        return list(self._circuits.values())

    def reset(self) -> None:
        self._circuits.clear()


provider_circuits = CircuitBreaker()
