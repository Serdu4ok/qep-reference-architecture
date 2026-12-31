# ADR 0008: Ship a demo backend instead of testing a public API

**Status:** Accepted
**Date:** 2026-12-04
**Related:** [`demo_backend/`](../demo_backend/README.md), [`templates/service/flow/order_flow.py`](../templates/service/flow/order_flow.py), [ADR 0004](0004-resumable-command-pipeline.md)

## Context

The reference implementation first drove dummyjson.com, a public demo
API. It was easy to start with, but it couldn't show why the
architecture exists:

- Its "checkout" was six fast calls. The cost QEP removes — many
  dependent steps, slow downstream systems, work that finishes in the
  background — never appeared, so start/stop slicing looked like
  ceremony.
- Writes were simulated and never persisted, so later steps had to
  work around ids that didn't exist.
- There was no state machine to violate, so negative tests had little
  to assert on, and no way to make a step fail on demand.
- CI depended on a third party, so live tests could only run nightly.

## Decision

Bundle a small fake backend, `demo_backend/`, as the system under
test: an order-fulfilment lifecycle of 16 steps across six API areas,
with configurable delays (`DEMO_PROFILE`: `realistic` ≈ 15 min per
order, `fast` ≈ 10 s, `instant`), five background steps that return
`202 Accepted` and must be polled, strict transitions (`409` with the
current and expected states), and failure injection (`DEMO_FAIL_STEP`,
once or always). It is deliberately a separate deployable that QEP only
knows by URL (`API_URL`), exactly like a real backend.

The domain is intentionally generic (order fulfilment) so it is
familiar to every reader and tied to no particular industry.

## Consequences

- The demo now *shows* the problem: on `realistic`, a manual run is a
  quarter of an hour of copy-pasting ids between 16+ requests; one
  QEP call does all of it.
- Everything runs locally and in CI with no network dependency, so
  unit, in-process integration (via `httpx.ASGITransport`), and live
  tests all run on every pull request.
- More code to maintain — about 1,000 lines plus 50 tests. It is kept
  out of `templates/` so adopters don't copy it; they point `API_URL`
  at their own backend instead.
- The demo backend is not a reference for building real services: it
  keeps state in memory and simulates background work by timestamps
  rather than real workers (see its README's design notes).
