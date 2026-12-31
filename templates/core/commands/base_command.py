from abc import ABC, abstractmethod
from typing import Any


class BaseCommand(ABC):
    """
    Single step in a workflow pipeline.

    Subclass this for every step in your flow:

        class SubmitOrder(BaseCommand):
            step_name = "SubmitOrder"
            requires = ("order_id", "items")
            produces = ("status",)

            def is_done(self, client, model) -> bool:
                return reached(model, "SUBMITTED")

            async def execute(self, client, model: OrderLifecycle):
                order = await client.orders.submit_order(model.order_id)
                model.status = order["status"]

    See service/flow/steps/ for the 16 real ones.

    The step contract — what makes start/stop/resume trustworthy:

    - `requires`: model fields that must be set before the step runs.
      The pipeline checks them and fails fast with a clear message
      instead of letting the step send `None` to the backend.
    - `produces`: model fields the step must have set when it returns.
      Checked after `execute`, so a step that silently does nothing is
      caught at that step, not three steps later.
    - `is_done`: whether the step's effect already exists (e.g. the
      order is already SUBMITTED). In resume mode the pipeline skips
      done steps, so an existing entity continues from where it is.

    Commands mutate the shared domain model in place — read prior-step
    output off it and write your own result back.
    """

    step_name: str
    requires: tuple[str, ...] = ()
    produces: tuple[str, ...] = ()

    def is_done(self, client: Any, model: Any) -> bool:
        """Override for steps that can be skipped when resuming."""
        return False

    @abstractmethod
    async def execute(self, client: Any, model: Any) -> None: ...
