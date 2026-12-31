"""Steps 6–10: pick products, build the DRAFT order, submit it."""

from typing import TYPE_CHECKING

from core.cache.auth_cache import StaticCache
from core.commands.base_command import BaseCommand
from core.factories.order_factory import OrderItemFactory
from core.models.order import OrderLifecycle
from service.flow.steps.common import apply_order, reached

if TYPE_CHECKING:
    from src.main_api import MainApi


class LoadCatalog(BaseCommand):
    """
    Reference data: fetched once, then served from StaticCache for every
    later run (ADR 0005). Stock levels may be a little stale; that's
    fine for picking products — the backend still checks real stock at
    ReserveInventory.
    """

    step_name = "LoadCatalog"
    produces = ("available_product_ids",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        # Only AddItems needs the catalog; once items exist, skip it.
        return bool(model.available_product_ids or model.items)

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        bucket = StaticCache().get(model.username)
        if "products" not in bucket:
            bucket["products"] = await client.catalog.list_products()
        model.available_product_ids = [
            p["id"] for p in bucket["products"] if p["stock"] > 0
        ]


class CreateOrder(BaseCommand):
    step_name = "CreateOrder"
    requires = (
        "customer_id",
        "shipping_address_id",
        "billing_address_id",
        "payment_method_id",
    )
    produces = ("order_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return model.order_id is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        order = await client.orders.create_order(
            model.customer_id,
            model.shipping_address_id,
            model.billing_address_id,
            model.payment_method_id,
        )
        apply_order(model, order)


class AddItems(BaseCommand):
    """One API call per item, exactly as a manual tester would do it."""

    step_name = "AddItems"
    requires = ("order_id", "available_product_ids")
    produces = ("items",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return bool(model.items)

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        factory = OrderItemFactory()
        product_ids = model.available_product_ids[: model.item_count]
        for product_id in product_ids:
            item = factory.create(product_id=product_id)
            order = await client.orders.add_item(
                model.order_id, item.product_id, item.quantity
            )
            apply_order(model, order)


class ApplyPromotion(BaseCommand):
    """Optional: skipped when the run has no promotion code."""

    step_name = "ApplyPromotion"
    requires = ("order_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return (
            not model.promotion_code
            or model.applied_promotion_code is not None
            or reached(model, "SUBMITTED")
        )

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        if not model.promotion_code:
            return
        order = await client.orders.apply_promotion(
            model.order_id, model.promotion_code
        )
        apply_order(model, order)


class SubmitOrder(BaseCommand):
    step_name = "SubmitOrder"
    requires = ("order_id", "items")
    produces = ("status",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "SUBMITTED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        apply_order(model, await client.orders.submit_order(model.order_id))
