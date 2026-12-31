"""FastAPI dependencies and the shared runners every step route uses."""

from collections.abc import Callable, Iterable

from fastapi import Request

from demo_backend.config import Settings
from demo_backend.errors import DemoError
from demo_backend.lifecycle import (
    BACKGROUND_STEPS,
    delay_for,
    injected_message,
    load_order,
    record_failure,
    require_status,
    start_background,
)
from demo_backend.models import Order, OrderStatus
from demo_backend.store import Store


def get_store(request: Request) -> Store:
    return request.app.state.store


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def current_user(request: Request) -> str:
    """Require a valid `Authorization: Bearer <token>` header."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise DemoError(401, "Missing bearer token")
    username = get_store(request).user_for(token)
    if username is None:
        raise DemoError(401, "Invalid or expired token")
    return username


async def simulate_latency(request: Request, step: str) -> None:
    """Wait as long as a slow downstream dependency would."""
    store = get_store(request)
    seconds = delay_for(store.settings, store.rng, step)
    if seconds > 0:
        await request.app.state.sleep(seconds)


def fail_if_injected(request: Request, step: str, key: str) -> None:
    """503 for synchronous steps targeted by DEMO_FAIL_STEP."""
    if get_store(request).should_fail(step, key):
        raise DemoError(503, injected_message(step), step=step)


async def run_sync_step(
    request: Request,
    order_id: str,
    step: str,
    allowed: Iterable[OrderStatus],
    apply: Callable[[Order, Store], None],
) -> Order:
    """
    Check state, wait, then re-check and mutate under the lock.

    The re-check matters: while this request was "waiting on a
    downstream service", a concurrent request may have moved the order.
    """
    store = get_store(request)
    allowed = tuple(allowed)
    require_status(load_order(store, order_id), allowed, step)
    await simulate_latency(request, step)
    async with store.lock:
        order = load_order(store, order_id)
        require_status(order, allowed, step)
        if store.should_fail(step, order_id):
            message = injected_message(step)
            record_failure(order, step, store.now(), message)
            raise DemoError(503, message, step=step)
        order.last_error = None
        apply(order, store)
        order.updated_at = store.now()
        return order


async def start_background_step(
    request: Request, order_id: str, step: str
) -> Order:
    """Accept a background step (the route returns 202) and plan it."""
    store = get_store(request)
    spec = BACKGROUND_STEPS[step]
    async with store.lock:
        order = load_order(store, order_id)
        require_status(order, (spec.requires,), step)
        start_background(store, order, step)
        return order
