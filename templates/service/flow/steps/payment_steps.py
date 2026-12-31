"""Steps 11, 12, 14: risk check, payment authorization, invoicing."""

from typing import TYPE_CHECKING

from core.commands.base_command import BaseCommand
from core.models.order import OrderLifecycle
from service.flow.steps.common import (
    apply_order,
    reached,
    run_background_step,
)

if TYPE_CHECKING:
    from src.main_api import MainApi


class RiskCheck(BaseCommand):
    """Background step: start it (unless already running), then wait."""

    step_name = "RiskCheck"
    requires = ("order_id",)
    produces = ("risk_score",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "RISK_APPROVED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        await run_background_step(
            client,
            model,
            self.step_name,
            start=client.payments.start_risk_check,
            in_progress=("RISK_REVIEW",),
            target_status="RISK_APPROVED",
        )


class AuthorizePayment(BaseCommand):
    """Slow synchronous call — no polling, just a long response."""

    step_name = "AuthorizePayment"
    requires = ("order_id",)
    produces = ("authorization_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "PAYMENT_AUTHORIZED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        order = await client.payments.authorize_payment(model.order_id)
        apply_order(model, order)


class GenerateInvoice(BaseCommand):
    """Background step: start it (unless already running), then wait."""

    step_name = "GenerateInvoice"
    requires = ("order_id",)
    produces = ("invoice_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return reached(model, "INVOICED")

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        await run_background_step(
            client,
            model,
            self.step_name,
            start=client.payments.start_invoice,
            in_progress=("INVOICING",),
            target_status="INVOICED",
        )
