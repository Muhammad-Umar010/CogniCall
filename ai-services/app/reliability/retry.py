"""Bounded retry with exponential backoff and jitter."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def retry_async(
    func: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base_delay: float = 0.05,
    max_delay: float = 2.0,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
    skip: tuple[type[BaseException], ...] = (),
) -> T:
    last: BaseException | None = None
    for attempt in range(max(1, attempts)):
        try:
            return await func()
        except skip:
            raise
        except retry_on as exc:
            last = exc
            if attempt + 1 >= attempts:
                raise
            delay = min(max_delay, base_delay * (2**attempt))
            delay *= 0.5 + random.random()
            await asyncio.sleep(delay)
    assert last is not None
    raise last
