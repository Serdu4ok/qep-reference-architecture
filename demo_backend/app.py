"""App factory for the QEP Demo Backend.

Run with `python -m demo_backend` (see `__main__.py`) or
`uvicorn demo_backend.app:create_app --factory`.
"""

import asyncio
import random
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from demo_backend.config import Settings
from demo_backend.errors import DemoError
from demo_backend.routes import (
    admin,
    auth,
    catalog,
    customers,
    fulfilment,
    orders,
    payments,
)
from demo_backend.store import Store

DESCRIPTION = """
A fake order-fulfilment system for QEP to test against: 16 dependent
steps from login to delivery, slow synchronous calls, background steps
(202 Accepted, poll `GET /orders/{id}`), strict state transitions
(409 on an invalid step), and failure injection via `DEMO_FAIL_STEP`.
Timing comes from `DEMO_PROFILE` (`realistic` ≈ 15 min per order,
`fast` ≈ 10 s, `instant` = no waiting).
"""


async def _demo_error_handler(request: Request, exc: DemoError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.message, **exc.extra},
    )


def create_app(
    settings: Settings | None = None,
    clock: Callable[[], float] = time.time,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    seed: int | None = None,
) -> FastAPI:
    """
    Build the app. Tests inject `clock` and `sleep` to fast-forward
    time, and `seed` for deterministic jitter and risk scores.
    """
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="QEP Demo Backend", version="1.0.0", description=DESCRIPTION
    )
    app.state.settings = settings
    app.state.sleep = sleep
    app.state.store = Store(settings, clock=clock, rng=random.Random(seed))
    app.add_exception_handler(DemoError, _demo_error_handler)
    for module in (
        admin,
        auth,
        customers,
        catalog,
        orders,
        payments,
        fulfilment,
    ):
        app.include_router(module.router)
    return app
