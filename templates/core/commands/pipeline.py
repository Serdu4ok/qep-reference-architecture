import time
from typing import Any

from core.commands.base_command import BaseCommand
from core.exceptions import (
    PipelineConfigError,
    StepExecutionError,
    StepPreconditionError,
)
from src.logger import get_logger

logger = get_logger("pipeline")


class PipelineListener:
    """
    Receives one event per step. Subclass to report progress — e.g. a
    job record that shows the current step while a long flow runs. The
    default implementation only logs.
    """

    def step_started(self, step: str) -> None:
        logger.info("Executing step: %s", step)

    def step_skipped(self, step: str, reason: str) -> None:
        logger.info("Skipping step: %s (%s)", step, reason)

    def step_finished(self, step: str, seconds: float) -> None:
        logger.info("Finished step: %s in %.2fs", step, seconds)

    def step_failed(self, step: str, error: BaseException, seconds: float):
        logger.warning("Step %s failed after %.2fs: %s", step, seconds, error)


def missing_fields(model: Any, fields: tuple[str, ...]) -> list[str]:
    """Fields that are absent, None, empty, or False on the model."""
    return [name for name in fields if not getattr(model, name, None)]


class CommandPipeline:
    """
    Executes a sequence of BaseCommand objects against a shared model.

    - `start` / `stop` run a named slice, inclusive on both ends.
      Unknown names, or a stop before the start, raise
      PipelineConfigError before anything runs.
    - `skip_done=True` (resume mode) skips every step whose `is_done`
      says its effect already exists, so a half-finished entity simply
      continues.
    - Each step's `requires` is checked before it runs
      (StepPreconditionError) and its `produces` after it returns.
    - A failing step raises StepExecutionError carrying the step name
      and the model as it was left — enough to resume from there.

    Usage:
        model = await CommandPipeline().execute(
            commands=[StepA(), StepB(), StepC()],
            client=my_client,
            model=model,
            start="StepB",
            stop="StepC",
        )
    """

    async def execute(
        self,
        commands: list[BaseCommand],
        client: Any,
        model: Any,
        start: str | None = None,
        stop: str | None = None,
        skip_done: bool = False,
        listener: PipelineListener | None = None,
    ) -> Any:
        listener = listener or PipelineListener()
        selected = self.select(commands, start, stop)

        for command in selected:
            name = command.step_name
            if skip_done and command.is_done(client, model):
                listener.step_skipped(name, "already done")
                continue

            missing = missing_fields(model, command.requires)
            if missing:
                raise StepPreconditionError(
                    name,
                    missing,
                    hint="Run the earlier steps first, or resume an "
                    "existing entity so its state is loaded.",
                )

            listener.step_started(name)
            began = time.monotonic()
            try:
                await command.execute(client, model)
                not_produced = missing_fields(model, command.produces)
                if not_produced:
                    raise RuntimeError(
                        f"{name} returned without setting "
                        f"{', '.join(not_produced)}"
                    )
            except Exception as exc:
                listener.step_failed(name, exc, time.monotonic() - began)
                raise StepExecutionError(name, model, exc) from exc
            listener.step_finished(name, time.monotonic() - began)

        return model

    @staticmethod
    def select(
        commands: list[BaseCommand], start: str | None, stop: str | None
    ) -> list[BaseCommand]:
        names = [c.step_name for c in commands]
        for label, value in (("start", start), ("stop", stop)):
            if value is not None and value not in names:
                raise PipelineConfigError(
                    f"Unknown {label} step {value!r}. "
                    f"Valid steps: {', '.join(names)}"
                )
        first = names.index(start) if start else 0
        last = names.index(stop) if stop else len(names) - 1
        if last < first:
            raise PipelineConfigError(
                f"stop step {stop!r} comes before start step {start!r}"
            )
        return commands[first : last + 1]
