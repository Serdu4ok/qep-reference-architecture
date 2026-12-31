from api_client.api_support import ApiSupport
from core.commands.pipeline import PipelineListener
from core.factories.order_factory import OrderLifecycleFactory
from core.models.order import OrderLifecycle, OrderLifecycleParams
from service.flow.order_flow import OrderLifecycleFlow
from service.flow.order_resume import load_order_lifecycle
from src.main_api import MainApi


class MainFlow:
    """
    Composes the three things a workflow needs, as separate parts:

    - `self.api` — the MainApi (every area's API class); this is the
      `client` every command receives.
    - factories — generate inputs (`self.order_factory`).
    - flows — ordered commands (`self.order_flow`).

    MainFlow *has* a MainApi rather than *being* one, so adding areas
    doesn't grow this class, and commands can't reach orchestration
    methods by accident. Create one per run (ADR 0007): it owns that
    run's auth token.

    Register your own factories and flows the same way:

        self.invoice_factory = InvoiceFactory()
        self.invoice_flow = InvoiceFlow()
    """

    def __init__(self, api_client: ApiSupport | None = None) -> None:
        self.api = MainApi(api_client)
        self.order_factory = OrderLifecycleFactory()
        self.order_flow = OrderLifecycleFlow()

    async def run_order_lifecycle(
        self,
        params: OrderLifecycleParams,
        listener: PipelineListener | None = None,
    ) -> OrderLifecycle:
        """
        Create a new order (default) or continue an existing one.

        - New: the factory generates every input; `start`/`stop` pick a
          slice. Starting mid-flow without earlier output fails fast
          with StepPreconditionError naming the missing fields.
        - Resume (`order_id` set): log in, load the order's real state
          from the backend, then skip every step that's already done —
          including waiting out a background step that's in progress.
          An explicit `start` overrides the skipping.
        """
        model = self.order_factory.create(params)
        if params.order_id is None:
            return await self.order_flow.run(
                client=self.api,
                model=model,
                start=params.start,
                stop=params.stop,
                listener=listener,
            )

        await self.order_flow.run(
            client=self.api, model=model, start="Login", stop="Login"
        )
        model = await load_order_lifecycle(self.api, params.order_id, model)
        return await self.order_flow.run(
            client=self.api,
            model=model,
            start=params.start,
            stop=params.stop,
            skip_done=params.start is None,
            listener=listener,
        )
