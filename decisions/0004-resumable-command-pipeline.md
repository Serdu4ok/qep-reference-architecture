# ADR 0004: Resumable Command Pipeline with named start/stop

**Status:** Accepted (amended 2026-12-04 by [ADR 0009](0009-resume-from-entity-state.md))
**Date:** 2026-10-19
**Related:** [Principle 3](../principles.md), [`templates/core/commands/pipeline.py`](../templates/core/commands/pipeline.py)

## Context

Workflows like "create → configure → activate → finalize" are expensive
to run end-to-end just to test the "finalize" step in isolation. A plain
loop over a command list offers no way to skip already-verified steps or
to stop early for a test that only cares about an intermediate state.

## Decision

`CommandPipeline.execute(commands, client, model, start, stop)` runs the
named slice of commands, inclusive on both ends. A factory builds
`model` once up front; each executed command mutates that same model in
place; the pipeline returns the model, however far it got.

The slice is validated before anything runs: an unknown step name, or a
`stop` that comes before `start`, raises `PipelineConfigError` listing
the valid step names. (The first version silently ran nothing for an
unknown `start` — a typo looked like success.)

How a run can safely start mid-flow — the step contract (`requires`,
`produces`, `is_done`) and resuming from an existing entity — is
[ADR 0009](0009-resume-from-entity-state.md).

## Consequences

- A test can run any slice — e.g. `stop="SubmitOrder"` to get an order
  ready for manual testing, without the 6 steps after it.
- The model is the record of what happened. For live progress the
  pipeline also emits one event per step (`PipelineListener`:
  started / skipped / finished / failed, with timings); the default
  listener only logs.
- A step that raises is wrapped in `StepExecutionError`, which carries
  the step name, the model as earlier steps left it, and the original
  error as `__cause__` — enough for the caller to resume from there.
- This is more machinery than a single `MainFlow` method needs;
  `guides/service-guide.md` is explicit that most new endpoints should
  reach for a plain method first and this pipeline only when partial
  execution is a real requirement.
