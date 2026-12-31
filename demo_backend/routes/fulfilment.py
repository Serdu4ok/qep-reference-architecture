"""Inventory reservation, packing/shipping, and delivery."""

from fastapi import APIRouter, Depends, Request

from demo_backend.deps import current_user, start_background_step
from demo_backend.models import Order

router = APIRouter(
    prefix="/orders/{order_id}",
    tags=["Fulfilment"],
    dependencies=[Depends(current_user)],
)


@router.post("/inventory/reservation", status_code=202, response_model=Order)
async def reserve_inventory(order_id: str, request: Request) -> Order:
    """Background: PAYMENT_AUTHORIZED → INVENTORY_RESERVING → RESERVED."""
    return await start_background_step(request, order_id, "reserve_inventory")


@router.post("/shipment", status_code=202, response_model=Order)
async def start_shipment(order_id: str, request: Request) -> Order:
    """Background: INVOICED → PACKING → PACKED → SHIPPED (+ tracking)."""
    return await start_background_step(request, order_id, "shipment")


@router.post("/delivery", status_code=202, response_model=Order)
async def start_delivery(order_id: str, request: Request) -> Order:
    """Background: SHIPPED → OUT_FOR_DELIVERY → DELIVERED (captured)."""
    return await start_background_step(request, order_id, "delivery")
