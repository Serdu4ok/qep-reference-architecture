"""Steps 13, 15, 16: inventory, packing and shipping, delivery."""

from typing import TYPE_CHECKING

from core.commands.base_command import BaseCommand
from core.models.order import OrderLifecycle
from service.flow.steps.common import reached, run_background_step

if TYPE_CHECKING:
    from src.main_api import MainApi


class ReserveInventory(BaseCommand):
    """Background step: start it (unless already running), then wait."""

    step_name = "ReserveInventory"
    requires = ("order_id",)
    produces = ("status",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "INVENTORY_RESERVED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        await run_background_step(
            client,
            model,
            self.step_name,
            start=client.fulfilment.reserve_inventory,
            in_progress=("INVENTORY_RESERVING",),
            target_status="INVENTORY_RESERVED",
        )


class PackAndShip(BaseCommand):
    """The longest background step (PACKING → PACKED → SHIPPED)."""

    step_name = "PackAndShip"
    requires = ("order_id",)
    produces = ("tracking_number",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "SHIPPED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        await run_background_step(
            client,
            model,
            self.step_name,
            start=client.fulfilment.start_shipment,
            in_progress=("PACKING", "PACKED"),
            target_status="SHIPPED",
        )


class ConfirmDelivery(BaseCommand):
    """Background step: delivery also captures the payment."""

    step_name = "ConfirmDelivery"
    requires = ("order_id",)
    produces = ("payment_captured",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "DELIVERED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        await run_background_step(
            client,
            model,
            self.step_name,
            start=client.fulfilment.start_delivery,
            in_progress=("OUT_FOR_DELIVERY",),
            target_status="DELIVERED",
        )
