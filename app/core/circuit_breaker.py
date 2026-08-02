"""Minimal circuit breaker for async callables.

`pybreaker`'s `call_async` turned out to require Tornado's old `@gen.coroutine`
style to even import correctly -- it's not a plain-asyncio API despite the
name, so it's not usable here without pulling in Tornado as a dependency.
This is a small, native-asyncio implementation of the same pattern instead.
"""

import time
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import TypeVar

T = TypeVar("T")


class BreakerState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpenError(Exception):
    """Raised when the breaker is open and a call is rejected without being tried."""


class AsyncCircuitBreaker:
    """Opens after `fail_max` consecutive failures and fails fast for
    `reset_timeout` seconds before allowing a single trial call (half-open)
    to decide whether to close again or reopen."""

    def __init__(self, fail_max: int = 5, reset_timeout: float = 30.0) -> None:
        self._fail_max = fail_max
        self._reset_timeout = reset_timeout
        self._state = BreakerState.CLOSED
        self._fail_count = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> BreakerState:
        if (
            self._state == BreakerState.OPEN
            and self._opened_at is not None
            and time.monotonic() - self._opened_at >= self._reset_timeout
        ):
            self._state = BreakerState.HALF_OPEN
        return self._state

    async def call(
        self, func: Callable[..., Awaitable[T]], *args: object, **kwargs: object
    ) -> T:
        current_state = self.state
        if current_state == BreakerState.OPEN:
            raise CircuitBreakerOpenError(
                f"circuit breaker open -- failing fast for {self._reset_timeout}s after "
                f"{self._fail_count} consecutive failures"
            )
        try:
            result = await func(*args, **kwargs)
        except Exception:
            self._fail_count += 1
            if current_state == BreakerState.HALF_OPEN or self._fail_count >= self._fail_max:
                self._state = BreakerState.OPEN
                self._opened_at = time.monotonic()
            raise
        else:
            self._fail_count = 0
            self._state = BreakerState.CLOSED
            self._opened_at = None
            return result
