# ADR 0009: Resume from the entity's real state, guarded by step contracts

**Status:** Accepted
**Date:** 2026-12-04
**Related:** [ADR 0004](0004-resumable-command-pipeline.md), [`templates/core/commands/base_command.py`](../templates/core/commands/base_command.py), [`templates/service/flow/order_resume.py`](../templates/service/flow/order_resume.py), [diagram](../diagrams/resume-flow.md)

## Context

ADR 0004's `start=` skipped earlier steps "as long as `model` is seeded
with whatever those steps would have produced". In practice nobody can
seed that by hand: an order in the middle of its lifecycle has a
customer, two addresses, a payment method, items and a status, all
created by earlier steps. Three things went wrong in real use:

1. **Silent failures.** A step started without its inputs sent `None`
   to the backend and failed with an unrelated error several calls
   later.
2. **No way back in.** When step 12 of 16 failed on a flaky dependency,
   the only option was to start over with a new order — the most
   expensive way to recover from the cheapest kind of failure.
3. **Background steps.** An order caught mid-step (e.g. `RISK_REVIEW`)
   can't have that step started again — the backend returns `409`.

## Decision

**1. Every step declares a contract** (`BaseCommand`):

| Attribute | Checked | Purpose |
|---|---|---|
| `requires` | before the step runs | Fail fast with `StepPreconditionError` naming the missing fields |
| `produces` | after the step returns | Catch a step that silently did nothing, at that step |
| `is_done(client, model)` | in resume mode | Skip a step whose effect already exists |

**2. Resume loads state instead of asking for it.** Passing `order_id`
logs in, reads the order and its customer from the backend
(`load_order_lifecycle`), rebuilds the full model, and runs the flow
with `skip_done=True`: every step whose `is_done` is true is skipped,
wherever it is in the list. `stop` still applies; an explicit `start`
turns skipping off.

**3. Background steps resume mid-flight.** `run_background_step` only
starts the backend work if the order isn't already in that step's
in-progress status; either way it then waits for the target status.

**4. Failures carry the way back.** `StepExecutionError` (and its SDK
side, `FlowFailedError`) includes the partial model, so the caller
resumes with `order_id=error.model["order_id"]`. The model is kept
truthful on failure: if a background step fails, the order's rolled-back
status from the backend is copied onto the model.

## Consequences

- Recovering from a step-12 failure re-runs only steps 12–16 on the
  same order, instead of creating a new customer and order. The demo
  backend's `DEMO_FAIL_STEP` (once mode) exercises exactly this, and
  integration tests cover sync failures, background failures, resuming
  while a background step runs, and resuming an already-finished order
  (nothing runs).
- Every new step has to declare `requires`/`produces` and implement
  `is_done` to be resumable. Forgetting `is_done` is safe but wasteful:
  the step simply runs again on resume (and may be rejected by the
  backend if it isn't idempotent).
- `is_done` is derived from backend state (status rank, ids present),
  so it is only as reliable as what the backend exposes. A backend that
  can't report an entity's progress can't support resume this way.
- Hydration is per-entity code (`order_resume.py`). Each new resumable
  flow needs its own loader.
