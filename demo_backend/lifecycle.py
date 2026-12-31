"""Order state machine: transitions, background steps, injected failures.

Background steps don't use real background tasks. Starting one records a
plan of timestamped milestones; every read of the order applies whatever
milestones are already due. That keeps the backend deterministic, cheap
under hundreds of concurrent orders, and trivial to fast-forward in
tests by moving the injected clock.
"""

import random
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

from demo_backend.config import STEP_DELAYS, Settings
from demo_backend.errors import DemoError
from demo_backend.models import (
    HistoryEntry,
    Order,
    OrderStatus,
    PendingOperation,
    StepError,
)
from demo_backend.store import BackgroundPlan, Store, to_datetime

S = OrderStatus

PROMOTIONS: dict[str, float] = {"WELCOME10": 0.10, "SPRING15": 0.15}
EXPIRED_PROMOTIONS: frozenset[str] = frozenset({"WINTER5"})


def injected_message(step: str) -> str:
    return f"Injected failure in {step} (DEMO_FAIL_STEP)"


def delay_for(settings: Settings, rng: random.Random, step: str) -> float:
    """Seconds a step takes under the active profile, with jitter."""
    base = STEP_DELAYS[step] * settings.delay_scale
    if base > 0 and settings.jitter > 0:
        base *= rng.uniform(1 - settings.jitter, 1 + settings.jitter)
    return base


# ── transitions ─────────────────────────────────────────────────────


def require_status(
    order: Order, allowed: Iterable[OrderStatus], step: str
) -> None:
    """409 with the current and expected states if the step can't run."""
    allowed = tuple(allowed)
    if order.status in allowed:
        return
    expected = [s.value for s in allowed]
    raise DemoError(
        409,
        f"Cannot run {step}: order {order.id} is {order.status.value}, "
        f"expected {' or '.join(expected)}",
        step=step,
        status=order.status.value,
        expected=expected,
    )


def record(
    order: Order, status: OrderStatus, at: datetime, note: str | None = None
) -> None:
    order.status = status
    order.history.append(HistoryEntry(status=status, at=at, note=note))
    order.updated_at = at


def record_failure(order: Order, step: str, at: datetime, message: str):
    """Keep the status as-is so the same step can simply be retried."""
    order.last_error = StepError(step=step, message=message, at=at)
    order.history.append(
        HistoryEntry(status=order.status, at=at, note=f"{step} failed")
    )
    order.updated_at = at


def recalc_totals(order: Order) -> None:
    subtotal = round(sum(item.line_total for item in order.items), 2)
    rate = PROMOTIONS.get(order.promotion_code or "", 0.0)
    order.subtotal = subtotal
    order.discount = round(subtotal * rate, 2)
    order.total = round(subtotal - order.discount, 2)


# ── background steps ────────────────────────────────────────────────

Hook = Callable[[Order, Store], None]


@dataclass(frozen=True)
class BackgroundStep:
    """
    `milestones` are (fraction of total delay, status) pairs; the last
    one is the step's final state. `on_start` may reject the step
    (raise DemoError); `on_complete` runs at the final milestone.
    """

    requires: OrderStatus
    started: OrderStatus
    milestones: tuple[tuple[float, OrderStatus], ...]
    on_start: Hook | None = None
    on_complete: Hook | None = None


def _check_stock(order: Order, store: Store) -> None:
    for item in order.items:
        product = store.get_product(item.product_id)
        if product.stock < item.quantity:
            raise DemoError(
                409,
                f"Insufficient stock for {product.sku}",
                product_id=product.id,
                available=product.stock,
            )


def _take_stock(order: Order, store: Store) -> None:
    for item in order.items:
        store.get_product(item.product_id).stock -= item.quantity


def _score_risk(order: Order, store: Store) -> None:
    order.risk_score = store.rng.randint(1, 30)


def _issue_invoice(order: Order, store: Store) -> None:
    order.invoice_id = store.next_id("inv")


def _assign_tracking(order: Order, store: Store) -> None:
    order.tracking_number = f"TRK{store.next_number('trk'):08d}"


def _capture_payment(order: Order, store: Store) -> None:
    order.payment.captured = True


BACKGROUND_STEPS: dict[str, BackgroundStep] = {
    "risk_check": BackgroundStep(
        S.SUBMITTED,
        S.RISK_REVIEW,
        ((1.0, S.RISK_APPROVED),),
        on_complete=_score_risk,
    ),
    "reserve_inventory": BackgroundStep(
        S.PAYMENT_AUTHORIZED,
        S.INVENTORY_RESERVING,
        ((1.0, S.INVENTORY_RESERVED),),
        on_start=_check_stock,
        on_complete=_take_stock,
    ),
    "generate_invoice": BackgroundStep(
        S.INVENTORY_RESERVED,
        S.INVOICING,
        ((1.0, S.INVOICED),),
        on_complete=_issue_invoice,
    ),
    "shipment": BackgroundStep(
        S.INVOICED,
        S.PACKING,
        ((0.5, S.PACKED), (1.0, S.SHIPPED)),
        on_complete=_assign_tracking,
    ),
    "delivery": BackgroundStep(
        S.SHIPPED,
        S.OUT_FOR_DELIVERY,
        ((1.0, S.DELIVERED),),
        on_complete=_capture_payment,
    ),
}


def start_background(store: Store, order: Order, step: str) -> None:
    """Move the order into the step's in-progress state and plan it."""
    spec = BACKGROUND_STEPS[step]
    if spec.on_start is not None:
        spec.on_start(order, store)
    started = store.clock()
    total = delay_for(store.settings, store.rng, step)
    due = [(started + fraction * total, s) for fraction, s in spec.milestones]
    store.plans[order.id] = BackgroundPlan(
        step=step, due=due, fail=store.should_fail(step, order.id)
    )
    order.last_error = None
    record(order, spec.started, to_datetime(started))
    order.pending = PendingOperation(
        step=step,
        started_at=to_datetime(started),
        ready_at=to_datetime(due[-1][0]),
    )


def advance(store: Store, order: Order) -> None:
    """Apply every milestone of the running background step that's due.

    An injected failure surfaces at the final milestone: the order goes
    back to the step's required status with `last_error` set, so the
    same step can be started again.
    """
    plan = store.plans.get(order.id)
    if plan is None:
        return
    spec = BACKGROUND_STEPS[plan.step]
    now = store.clock()
    while plan.due and plan.due[0][0] <= now:
        timestamp, status = plan.due.pop(0)
        at = to_datetime(timestamp)
        if plan.due:
            record(order, status, at)
            continue
        # Final milestone: the step either completes or fails.
        del store.plans[order.id]
        order.pending = None
        if plan.fail:
            order.status = spec.requires
            record_failure(order, plan.step, at, injected_message(plan.step))
            return
        if spec.on_complete is not None:
            spec.on_complete(order, store)
        record(order, status, at)


def load_order(store: Store, order_id: str) -> Order:
    """Fetch an order with all due background progress applied."""
    order = store.get_order(order_id)
    advance(store, order)
    return order
