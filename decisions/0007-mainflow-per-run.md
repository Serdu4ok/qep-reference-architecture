# ADR 0007: A fresh MainFlow per run, composed of separate parts

**Status:** Accepted (amended 2026-12-04: one per *job*, composition)
**Date:** 2026-10-19
**Related:** [Principle 7](../principles.md), [`templates/src/main_flow.py`](../templates/src/main_flow.py), [`templates/service/routes/order_routes.py`](../templates/service/routes/order_routes.py), [ADR 0010](0010-flows-run-as-background-jobs.md)

## Context

`MainFlow` brings together every area's API class, the factories and
the flows, and it holds the auth token that a flow's `Login` step sets.
A single global instance shared across runs would leak that token (and
any other per-run state) from one caller into another — for example,
two concurrent order flows running as different users.

The first version also made `MainFlow` *inherit* from `MainApi`. Every
new area then grew `MainFlow`'s surface, and commands — which receive
the client — could call orchestration methods by accident.

## Decision

- **One per run.** Each background job creates its own instance —
  `MainFlow().run_order_lifecycle(params, listener)` inside the job's
  runner — and drops it when the run ends. The test side follows the
  same rule: the `api` fixture is a function-scoped `MainApi`, with
  `clear_session()` on teardown.
- **Composition, not inheritance.** `MainFlow` *has* a MainApi
  (`self.api`), factories (`self.order_factory`) and flows
  (`self.order_flow`). Commands receive `self.api` as their client.

## Consequences

- Concurrent runs can't see each other's tokens or partial models,
  which is what makes 20 parallel orders safe.
- What *should* be shared across runs is shared deliberately, through
  the caches (ADR 0005): one cached login per user, one cached
  catalog — not through a shared `MainFlow`.
- Every run pays `MainFlow` construction cost: a few plain object
  allocations, no network I/O.
- Adding an area touches `MainApi` only; `MainFlow` changes only when a
  new factory or flow is added.
