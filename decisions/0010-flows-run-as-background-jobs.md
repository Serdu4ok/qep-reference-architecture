# ADR 0010: Run flows as background jobs — start, then poll

**Status:** Accepted
**Date:** 2026-12-04
**Related:** [Principle 6](../principles.md), [`templates/service/jobs/job_manager.py`](../templates/service/jobs/job_manager.py), [`templates/service/routes/order_routes.py`](../templates/service/routes/order_routes.py), [diagram](../diagrams/job-lifecycle.md)

## Context

A realistic order lifecycle takes about 15 minutes because its
dependencies are slow — QEP can't make the backend faster. Running it
inside one HTTP request breaks three ways:

- Every client, proxy and load balancer between the caller and the QEP
  Service has a timeout, usually far below 15 minutes.
- The caller learns nothing until the end: not which step is running,
  not which one is slow.
- Running many orders at once — the actual win over doing it by hand —
  needs the caller to manage N open requests.

## Decision

Every flow run is a **job**:

- `POST /api/orders/lifecycle/jobs` validates the request (an unknown
  step or impossible slice is a `422` before anything starts), starts
  the flow as a background asyncio task, and returns `202` with the job.
- `POST /api/orders/lifecycle/jobs/batch {count, params}` starts
  `count` independent runs at once.
- `GET /api/jobs/{id}` returns the job: `status` (`queued` → `running`
  → `succeeded` | `failed`), `current_step`, `completed_steps`,
  `skipped_steps`, a timed record of each step, and `result` — the full
  model on success, the partial model on failure (its `order_id`
  resumes it, ADR 0009).
- The SDK keeps the simple call: `service.orders.run_lifecycle()`
  starts a job and polls it, raising `FlowFailedError` on failure.
  `start_lifecycle`, `start_batch`/`run_batch` and `service.jobs.wait`
  expose the parts.

`JobManager` runs at most `QEP_MAX_CONCURRENT_FLOWS` jobs at once (the
rest wait as `queued`) and keeps finished jobs for `QEP_JOB_TTL_SECONDS`.
Progress comes from the pipeline's listener hook — the flow code knows
nothing about jobs.

**Jobs live in the QEP Service's memory.** A restart loses running and
finished jobs.

## Consequences

- Flow length no longer matters to the transport: every HTTP call is
  short, and the SDK's default timeout dropped from 120 s to 30 s.
- Concurrency becomes the headline result: on the demo backend's `fast`
  profile, 1 order took 10.3 s and 5 concurrent orders 11.3 s — about
  52 s one by one (`tests/api/test_jobs.py` asserts batch < 2× single).
  On the `realistic` profile, 10 concurrent orders were all delivered
  in 15.8 minutes — about 148 minutes back to back.
- In-memory jobs are the right weight for a test tool that runs next to
  a suite, and keep the reference implementation dependency-free. They
  are the wrong weight once several QEP Service replicas run behind a
  load balancer, or jobs must survive deploys. The upgrade path, in
  order of effort:
  1. Keep `JobManager`'s interface, store `Job` records in Redis or a
     database so any replica can answer `GET /api/jobs/{id}`.
  2. Move execution to a task queue (Arq, Celery, RQ, or a workflow
     engine such as Temporal) when runs must survive a crash mid-flow.
     Resume (ADR 0009) already makes a lost run recoverable by
     `order_id`, which is why this can wait.
- The synchronous `POST /api/orders/lifecycle` route was removed rather
  than kept alongside: one way to run a flow, with one error format.
