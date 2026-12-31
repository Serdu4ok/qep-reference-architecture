"""Rebuild an OrderLifecycle model from an order that already exists.

This is what makes "resume from the middle" real rather than
hand-waved: instead of asking the caller to seed every id the earlier
steps would have produced, read the entity's actual state from the
backend and let each step's `is_done` decide what's left.
"""

from typing import TYPE_CHECKING

from core.exceptions import PipelineConfigError
from core.models.customer import AddressDetails, CustomerDetails
from core.models.order import OrderLifecycle
from service.flow.steps.common import apply_order

if TYPE_CHECKING:
    from src.main_api import MainApi


def _address(addresses: dict[str, dict], address_id: str) -> AddressDetails:
    raw = addresses[address_id]
    return AddressDetails(**{k: raw[k] for k in AddressDetails.model_fields})


async def load_order_lifecycle(
    client: "MainApi", order_id: str, base: OrderLifecycle
) -> OrderLifecycle:
    """
    Return `base` (credentials, item_count, promotion code from the
    request) overlaid with everything the backend knows about the order
    and its customer. Requires an authenticated client.
    """
    order = await client.orders.get_order(order_id, is_neg=True)
    if "id" not in order:
        raise PipelineConfigError(
            f"Cannot resume order {order_id}: "
            f"{order.get('message', 'not found')}"
        )
    customer = await client.customers.get_customer(order["customer_id"])
    addresses = {a["id"]: a for a in customer["addresses"]}
    method = next(
        m
        for m in customer["payment_methods"]
        if m["id"] == order["payment_method_id"]
    )

    model = base.model_copy(
        update={
            "customer": CustomerDetails(
                **{k: customer[k] for k in CustomerDetails.model_fields}
            ),
            "customer_id": customer["id"],
            "shipping_address": _address(
                addresses, order["shipping_address_id"]
            ),
            "shipping_address_id": order["shipping_address_id"],
            "billing_address": _address(addresses, order["billing_address_id"]),
            "billing_address_id": order["billing_address_id"],
            "payment_method_id": method["id"],
            "payment_method_type": method["type"],
            "payment_method_label": method["label"],
        }
    )
    apply_order(model, order)
    return model
