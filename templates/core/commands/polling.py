"""Generic "wait until it's done" helper for background steps.

Many real backends accept a request (202) and finish the work later.
A step that depends on that work has to poll; keeping the loop here
means no command hand-rolls its own sleep/retry/timeout logic.
"""

import asyncio
import os
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

from core.exceptions import PollTimeoutError

T = TypeVar("T")

DEFAULT_INTERVAL_SECONDS = 1.0
DEFAULT_TIMEOUT_SECONDS = 900.0


def poll_interval() -> float:
    return float(
        os.environ.get("QEP_POLL_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS)
    )


def poll_timeout() -> float:
    return float(
        os.environ.get("QEP_POLL_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)
    )


async def poll_until(
    fetch: Callable[[], Awaitable[T]],
    is_done: Callable[[T], bool],
    *,
    description: str,
    interval: float | None = None,
    timeout: float | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> T:
    """
    Call `fetch` until `is_done(result)` is true and return that result.

    `is_done` may raise to abort early (e.g. the backend reported a
    failure). Raises PollTimeoutError after `timeout` seconds. Interval
    and timeout default to QEP_POLL_INTERVAL_SECONDS /
    QEP_POLL_TIMEOUT_SECONDS.
    """
    interval = poll_interval() if interval is None else interval
    timeout = poll_timeout() if timeout is None else timeout
    deadline = clock() + timeout
    while True:
        result = await fetch()
        if is_done(result):
            return result
        if clock() >= deadline:
            raise PollTimeoutError(
                f"Timed out after {timeout:g}s waiting for {description}"
            )
        await sleep(interval)
