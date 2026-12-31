from core.commands.base_command import BaseCommand
from core.commands.base_flow import BaseFlow
from core.models.order import OrderLifecycle
from service.flow.steps.customer_steps import (
    AddBillingAddress,
    AddPaymentMethod,
    AddShippingAddress,
    CreateCustomer,
    Login,
)
from service.flow.steps.fulfilment_steps import (
    ConfirmDelivery,
    PackAndShip,
    ReserveInventory,
)
from service.flow.steps.order_steps import (
    AddItems,
    ApplyPromotion,
    CreateOrder,
    LoadCatalog,
    SubmitOrder,
)
from service.flow.steps.payment_steps import (
    AuthorizePayment,
    GenerateInvoice,
    RiskCheck,
)


class OrderLifecycleFlow(BaseFlow):
    """
    The full order lifecycle, from login to delivery — 16 steps across
    the Auth, Customers, Catalog, Orders, Payments and Fulfilment areas.

    Every step reads earlier output from the shared `OrderLifecycle`
    model and writes its own result back, so `start=`/`stop=` can run
    any slice of it. Steps are split by area under `flow/steps/` to
    keep each file small.
    """

    def get_commands(self, model: OrderLifecycle) -> list[BaseCommand]:
        return [
            # Auth + Customers
            Login(),
            CreateCustomer(),
            AddShippingAddress(),
            AddBillingAddress(),
            AddPaymentMethod(),
            # Catalog + Orders
            LoadCatalog(),
            CreateOrder(),
            AddItems(),
            ApplyPromotion(),
            SubmitOrder(),
            # Payments + Fulfilment (mostly background steps)
            RiskCheck(),
            AuthorizePayment(),
            ReserveInventory(),
            GenerateInvoice(),
            PackAndShip(),
            ConfirmDelivery(),
        ]
