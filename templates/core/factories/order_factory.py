import os

from core.factories.base_factory import BaseFactory
from core.factories.customer_factory import AddressFactory, CustomerFactory
from core.models.order import (
    OrderItemRequest,
    OrderLifecycle,
    OrderLifecycleParams,
)


class OrderItemFactory(BaseFactory[OrderItemRequest]):
    """One order line; pass product_id=... — quantity is random 1–3."""

    def create(self, **overrides) -> OrderItemRequest:
        fields = {
            "product_id": "prd_1",
            "quantity": self.faker.random_int(min=1, max=3),
        }
        fields.update(overrides)
        return OrderItemRequest(**fields)


class OrderLifecycleFactory(BaseFactory[OrderLifecycle]):
    """
    Builds the initial OrderLifecycle model from request params — every
    input the 16 steps need, generated up front. The pipeline then
    mutates this same object step by step.
    """

    def __init__(self) -> None:
        super().__init__()
        self._customers = CustomerFactory()
        self._addresses = AddressFactory()

    def create(
        self, params: OrderLifecycleParams | None = None, **overrides
    ) -> OrderLifecycle:
        params = params or OrderLifecycleParams()
        fields = {
            # Test credentials live in env, never in code. See
            # config/.env.example for the demo backend's values.
            "username": os.environ.get("QEP_API_USERNAME", ""),
            "password": os.environ.get("QEP_API_PASSWORD", ""),
            "customer": self._customers.create(),
            "shipping_address": self._addresses.create(type="shipping"),
            "billing_address": self._addresses.create(type="billing"),
            "payment_method_type": params.payment_method_type,
            "payment_method_label": (
                f"Test {params.payment_method_type.replace('_', ' ')}"
            ),
            "item_count": params.item_count,
            "promotion_code": params.promotion_code,
        }
        fields.update(overrides)
        return OrderLifecycle(**fields)
