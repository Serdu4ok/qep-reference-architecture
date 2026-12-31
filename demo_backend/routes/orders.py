"""Order creation and the DRAFT-stage steps: items, promotion, submit."""

from fastapi import APIRouter, Depends, Request

from demo_backend.deps import (
    current_user,
    fail_if_injected,
    get_store,
    run_sync_step,
    simulate_latency,
)
from demo_backend.errors import DemoError
from demo_backend.lifecycle import (
    EXPIRED_PROMOTIONS,
    PROMOTIONS,
    load_order,
    recalc_totals,
    record,
)
from demo_backend.models import (
    ItemCreate,
    Order,
    OrderCreate,
    OrderItem,
    OrderStatus,
    PromotionApply,
)
from demo_backend.store import Store

MAX_QUANTITY_PER_PRODUCT = 10

router = APIRouter(
    prefix="/orders", tags=["Orders"], dependencies=[Depends(current_user)]
)


def _validate_references(store: Store, body: OrderCreate) -> None:
    """Addresses and payment method must belong to the customer."""
    customer = store.get_customer(body.customer_id)
    addresses = {a.id: a for a in customer.addresses}
    for field, kind in (
        ("shipping_address_id", "shipping"),
        ("billing_address_id", "billing"),
    ):
        address = addresses.get(getattr(body, field))
        if address is None or address.type != kind:
            raise DemoError(
                422, f"{field} must be a {kind} address of this customer"
            )
    if body.payment_method_id not in {m.id for m in customer.payment_methods}:
        raise DemoError(422, "payment_method_id must belong to this customer")


@router.post("", status_code=201, response_model=Order)
async def create_order(body: OrderCreate, request: Request) -> Order:
    store = get_store(request)
    _validate_references(store, body)
    await simulate_latency(request, "create_order")
    fail_if_injected(request, "create_order", body.customer_id)
    async with store.lock:
        now = store.now()
        order = Order(
            id=store.next_id("ord"),
            created_at=now,
            updated_at=now,
            **body.model_dump(),
        )
        record(order, OrderStatus.DRAFT, now)
        store.orders[order.id] = order
        return order


@router.get("/{order_id}", response_model=Order)
async def get_order(order_id: str, request: Request) -> Order:
    """Poll this to follow background steps (see `pending`)."""
    return load_order(get_store(request), order_id)


@router.post("/{order_id}/items", response_model=Order)
async def add_item(order_id: str, body: ItemCreate, request: Request):
    product = get_store(request).get_product(body.product_id)

    def apply(order: Order, store: Store) -> None:
        existing = next(
            (i for i in order.items if i.product_id == product.id), None
        )
        quantity = body.quantity + (existing.quantity if existing else 0)
        if quantity > MAX_QUANTITY_PER_PRODUCT:
            raise DemoError(
                422,
                f"At most {MAX_QUANTITY_PER_PRODUCT} units per product",
                product_id=product.id,
            )
        if existing is not None:
            order.items.remove(existing)
        order.items.append(
            OrderItem(
                product_id=product.id,
                title=product.title,
                unit_price=product.price,
                quantity=quantity,
                line_total=round(product.price * quantity, 2),
            )
        )
        recalc_totals(order)

    return await run_sync_step(
        request, order_id, "add_item", (OrderStatus.DRAFT,), apply
    )


@router.post("/{order_id}/promotion", response_model=Order)
async def apply_promotion(
    order_id: str, body: PromotionApply, request: Request
) -> Order:
    code = body.code.strip().upper()

    def apply(order: Order, store: Store) -> None:
        if code in EXPIRED_PROMOTIONS:
            raise DemoError(422, "Promotion code has expired", code=code)
        if code not in PROMOTIONS:
            raise DemoError(422, "Unknown promotion code", code=code)
        order.promotion_code = code
        recalc_totals(order)

    return await run_sync_step(
        request, order_id, "apply_promotion", (OrderStatus.DRAFT,), apply
    )


@router.post("/{order_id}/submit", response_model=Order)
async def submit_order(order_id: str, request: Request) -> Order:
    def apply(order: Order, store: Store) -> None:
        if not order.items:
            raise DemoError(422, "Order has no items")
        record(order, OrderStatus.SUBMITTED, store.now())

    return await run_sync_step(
        request, order_id, "submit_order", (OrderStatus.DRAFT,), apply
    )
