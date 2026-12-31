"""CommandPipeline / BaseFlow: slices, step contracts, resume, events."""

import pytest

from core.commands.base_command import BaseCommand
from core.commands.base_flow import BaseFlow
from core.commands.pipeline import CommandPipeline, PipelineListener
from core.exceptions import (
    PipelineConfigError,
    StepExecutionError,
    StepPreconditionError,
)


class Model:
    def __init__(self, **fields) -> None:
        self.ran: list[str] = []
        self.done: set[str] = set()
        for name, value in fields.items():
            setattr(self, name, value)


def make_step(
    name: str,
    fail: bool = False,
    requires: tuple[str, ...] = (),
    produces: tuple[str, ...] = (),
    sets: dict | None = None,
) -> BaseCommand:
    class Step(BaseCommand):
        step_name = name

        def is_done(self, client, model: Model) -> bool:
            return name in model.done

        async def execute(self, client, model: Model) -> None:
            model.ran.append(name)
            for field, value in (sets or {}).items():
                setattr(model, field, value)
            if fail:
                raise RuntimeError(f"{name} broke")

    Step.requires = requires
    Step.produces = produces
    return Step()


STEPS = ["A", "B", "C", "D", "E"]


def commands(fail_on: str | None = None) -> list[BaseCommand]:
    return [make_step(n, fail=n == fail_on) for n in STEPS]


async def run(start=None, stop=None, fail_on=None, **kwargs) -> Model:
    model = kwargs.pop("model", None) or Model()
    result = await CommandPipeline().execute(
        commands(fail_on),
        client=None,
        model=model,
        start=start,
        stop=stop,
        **kwargs,
    )
    assert result is model, "pipeline must return the same model"
    return model


# ── slices ──────────────────────────────────────────────────────────


async def test_runs_every_step_by_default():
    assert (await run()).ran == STEPS


@pytest.mark.parametrize(
    ("start", "stop", "expected"),
    [
        ("C", None, ["C", "D", "E"]),
        (None, "B", ["A", "B"]),
        ("B", "D", ["B", "C", "D"]),
        ("D", "D", ["D"]),
    ],
)
async def test_start_and_stop_are_inclusive(start, stop, expected):
    assert (await run(start=start, stop=stop)).ran == expected


@pytest.mark.parametrize(
    ("start", "stop", "message"),
    [
        ("Nope", None, "Unknown start step 'Nope'"),
        (None, "Nope", "Unknown stop step 'Nope'"),
        ("D", "B", "comes before start"),
    ],
)
async def test_impossible_slices_fail_before_anything_runs(
    start, stop, message
):
    model = Model()

    with pytest.raises(PipelineConfigError, match=message):
        await run(start=start, stop=stop, model=model)

    assert model.ran == []


async def test_unknown_step_error_lists_valid_steps():
    with pytest.raises(PipelineConfigError, match="Valid steps: A, B, C"):
        await run(start="Nope")


# ── contracts ───────────────────────────────────────────────────────


async def test_missing_requirement_fails_fast_naming_the_fields():
    steps = [make_step("Submit", requires=("order_id", "items"))]
    model = Model(order_id=None, items=[])

    with pytest.raises(StepPreconditionError) as caught:
        await CommandPipeline().execute(steps, None, model)

    assert caught.value.step == "Submit"
    assert caught.value.missing == ["order_id", "items"]
    assert model.ran == []


async def test_requirements_met_by_earlier_steps_pass():
    steps = [
        make_step("Create", produces=("order_id",), sets={"order_id": "o1"}),
        make_step("Submit", requires=("order_id",)),
    ]

    model = await CommandPipeline().execute(steps, None, Model(order_id=None))

    assert model.ran == ["Create", "Submit"]


async def test_step_that_does_not_produce_its_output_fails_there():
    steps = [make_step("Create", produces=("order_id",))]

    with pytest.raises(StepExecutionError, match="without setting order_id"):
        await CommandPipeline().execute(steps, None, Model(order_id=None))


# ── failures ────────────────────────────────────────────────────────


async def test_failure_carries_step_model_and_cause():
    model = Model()

    with pytest.raises(StepExecutionError) as caught:
        await run(fail_on="C", model=model)

    error = caught.value
    assert error.step == "C"
    assert error.model is model
    assert isinstance(error.cause, RuntimeError)
    assert error.__cause__ is error.cause
    assert model.ran == ["A", "B", "C"]


# ── resume (skip_done) ──────────────────────────────────────────────


async def test_skip_done_skips_finished_steps_anywhere_in_the_flow():
    model = Model()
    model.done = {"A", "B", "D"}

    await run(model=model, skip_done=True)

    assert model.ran == ["C", "E"]


async def test_without_skip_done_is_done_is_ignored():
    model = Model()
    model.done = set(STEPS)

    assert (await run(model=model)).ran == STEPS


# ── events ──────────────────────────────────────────────────────────


class Recorder(PipelineListener):
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def step_started(self, step):
        self.events.append(("started", step))

    def step_skipped(self, step, reason):
        self.events.append(("skipped", step))

    def step_finished(self, step, seconds):
        assert seconds >= 0
        self.events.append(("finished", step))

    def step_failed(self, step, error, seconds):
        self.events.append(("failed", step))


async def test_listener_sees_every_step_outcome():
    recorder = Recorder()
    model = Model()
    model.done = {"A"}

    with pytest.raises(StepExecutionError):
        await run(fail_on="C", model=model, skip_done=True, listener=recorder)

    assert recorder.events == [
        ("skipped", "A"),
        ("started", "B"),
        ("finished", "B"),
        ("started", "C"),
        ("failed", "C"),
    ]


async def test_base_flow_passes_options_through():
    class Flow(BaseFlow):
        def get_commands(self, model):
            return commands()

    model = Model()
    model.done = {"E"}
    result = await Flow().run(
        client=None, model=model, start="D", skip_done=True
    )

    assert result.ran == ["D"]
    assert Flow().step_names(None) == STEPS
