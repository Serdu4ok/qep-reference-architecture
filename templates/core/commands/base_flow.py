from abc import ABC, abstractmethod
from typing import Any

from core.commands.base_command import BaseCommand
from core.commands.pipeline import CommandPipeline, PipelineListener


class BaseFlow(ABC):
    """
    Abstract workflow orchestrator over CommandPipeline.

    Subclass and implement get_commands() to define your workflow:

        class OrderLifecycleFlow(BaseFlow):
            def get_commands(self, model) -> list[BaseCommand]:
                return [Login(), CreateCustomer(), ..., ConfirmDelivery()]

    Then call run() — optionally from any step to any other:

        model = await flow.run(
            client=main_flow,
            model=model,
            start="CreateOrder",
            stop="SubmitOrder",
        )
    """

    def __init__(self) -> None:
        self.pipeline = CommandPipeline()

    @abstractmethod
    def get_commands(self, model: Any) -> list[BaseCommand]: ...

    def step_names(self, model: Any) -> list[str]:
        return [c.step_name for c in self.get_commands(model)]

    async def run(
        self,
        client: Any,
        model: Any,
        start: str | None = None,
        stop: str | None = None,
        skip_done: bool = False,
        listener: PipelineListener | None = None,
    ) -> Any:
        """Run the flow; see CommandPipeline.execute for the options."""
        return await self.pipeline.execute(
            self.get_commands(model),
            client,
            model,
            start=start,
            stop=stop,
            skip_done=skip_done,
            listener=listener,
        )
