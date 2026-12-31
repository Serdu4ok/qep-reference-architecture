"""Risk check, payment authorization, and invoicing."""

from fastapi import APIRouter, Depends, Request

from demo_backend.deps import (
    current_user,
    run_sync_step,
    start_background_step,
)
from demo_backend.lifecycle import record
from demo_backend.models import Order, OrderStatus
from demo_backend.store import Store

router = APIRouter(
    prefix="/orders/{order_id}",
    tags=["Payments"],
    dependencies=[Depends(current_user)],
)


@router.post("/risk-check", status_code=202, response_model=Order)
async def start_risk_check(order_id: str, request: Request) -> Order:
    """Background: SUBMITTED → RISK_REVIEW → RISK_APPROVED."""
    return await start_background_step(request, order_id, "risk_check")


@router.post("/payment/authorize", response_model=Order)
async def authorize_payment(order_id: str, request: Request) -> Order:
    """Slow synchronous call: RISK_APPROVED → PAYMENT_AUTHORIZED."""

    def apply(order: Order, store: Store) -> None:
        order.payment.authorization_id = store.next_id("auth")
        order.payment.authorized_amount = order.total
        record(order, OrderStatus.PAYMENT_AUTHORIZED, store.now())

    return await run_sync_step(
        request,
        order_id,
        "authorize_payment",
        (OrderStatus.RISK_APPROVED,),
        apply,
    )


@router.post("/invoice", status_code=202, response_model=Order)
async def start_invoice(order_id: str, request: Request) -> Order:
    """Background: INVENTORY_RESERVED → INVOICING → INVOICED."""
    return await start_background_step(request, order_id, "generate_invoice")
