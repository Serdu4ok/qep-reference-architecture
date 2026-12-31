"""Helpers shared by the order-lifecycle steps."""

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from core.commands.polling import poll_until
from core.exceptions import FlowStepError
from core.models.order import OrderLifecycle

if TYPE_CHECKING:
    from src.main_api import MainApi

# The backend's order statuses in lifecycle order. In-progress states
# of background steps sit between the step's start and end states.
STATUS_SEQUENCE: tuple[str, ...] = (
    "DRAFT",
    "SUBMITTED",
    "RISK_REVIEW",
    "RISK_APPROVED",
    "PAYMENT_AUTHORIZED",
    "INVENTORY_RESERVING",
    "INVENTORY_RESERVED",
    "INVOICING",
    "INVOICED",
    "PACKING",
    "PACKED",
    "SHIPPED",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)
_RANK = {status: rank for rank, status in enumerate(STATUS_SEQUENCE)}


def reached(model: OrderLifecycle, status: str) -> bool:
    """True if the order is at `status` or any later status."""
    if model.status is None:
        return False
    return _RANK[model.status] >= _RANK[status]


def apply_order(model: OrderLifecycle, order: dict) -> None:
    """Copy the backend's view of the order onto the workflow model."""
    payment = order.get("payment") or {}
    model.order_id = order["id"]
    model.status = order["status"]
    model.items = order.get("items", [])
    model.applied_promotion_code = order.get("promotion_code")
    model.total = order.get("total")
    model.risk_score = order.get("risk_score")
    model.authorization_id = payment.get("authorization_id")
    model.payment_captured = bool(payment.get("captured"))
    model.invoice_id = order.get("invoice_id")
    model.tracking_number = order.get("tracking_number")


async def wait_for_order(
    client: "MainApi", order_id: str, target_status: str, step: str
) -> dict:
    """
    Poll the order until its background step reaches `target_status`.

    If the backend finishes the step with an error (`pending` cleared,
    `last_error` set), fail fast with FlowStepError instead of waiting
    for the timeout.
    """

    async def fetch() -> dict:
        return await client.orders.get_order(order_id)

    def is_done(order: dict) -> bool:
        if order.get("pending") is not None:
            return False
        if order["status"] == target_status:
            return True
        error = order.get("last_error")
        if error:
            raise FlowStepError(step, error["message"], entity=order)
        return False

    return await poll_until(
        fetch,
        is_done,
        description=f"{step}: order {order_id} to reach {target_status}",
    )


async def run_background_step(
    client: "MainApi",
    model: OrderLifecycle,
    step: str,
    start: Callable[[str], Awaitable[dict]],
    in_progress: tuple[str, ...],
    target_status: str,
) -> None:
    """
    Start a background step and wait for it — or, if a resumed order is
    already mid-step (status in `in_progress`), just wait. Starting it
    again would be rejected by the backend with a 409.
    """
    if model.status not in in_progress:
        apply_order(model, await start(model.order_id))
    try:
        order = await wait_for_order(
            client, model.order_id, target_status, step
        )
    except FlowStepError as exc:
        # Keep the model truthful: the backend rolled the order back.
        if exc.entity is not None:
            apply_order(model, exc.entity)
        raise
    apply_order(model, order)
