# Design Principles

Nine principles that generalize across every pattern in QEP. Each
one names a tension the code resolves — read these before `templates/` so
the code reads as deliberate rather than arbitrary.

---

## 1. Separate query construction from execution

A `{Domain}Payload` class builds a request description; a `{Domain}API`
class executes it. Neither knows how to do the other's job. This means you can
unit-test payload shape without a live backend, and swap the transport
(`ApiSupport`) without touching a single payload file.

**See:** [`guides/api-client-guide.md`](guides/api-client-guide.md),
[ADR 0006](decisions/0006-payload-api-split.md).

## 2. Make negative paths first-class, not an afterthought

A test asserting on an error is just as common as one asserting on
success — so error handling shouldn't force a try/except that success
tests don't need. `is_neg=True` returns the error as data instead of
raising, keeping both test shapes symmetric.

**See:** [ADR 0003](decisions/0003-is-neg-negative-test-mode.md).

## 3. Resumability over re-running everything

Multi-step setup (create → configure → activate → ...) is expensive to
redo from scratch every time a later step needs testing in isolation. A
pipeline that accepts named `start`/`stop` points lets you test step 4
without re-running steps 1–3 — and resuming an *existing* entity from
its real state means a failure at step 12 costs steps 12–16, not a
new run. Each step declares what it `requires` and `produces` so a
slice that can't work fails before it touches the backend.

**See:** [`diagrams/command-pipeline-start-stop.md`](diagrams/command-pipeline-start-stop.md),
[`diagrams/resume-flow.md`](diagrams/resume-flow.md),
[ADR 0004](decisions/0004-resumable-command-pipeline.md),
[ADR 0009](decisions/0009-resume-from-entity-state.md).

## 4. One shared transport, many thin domain wrappers

Every `{Domain}API` class receives the same `ApiSupport` instance rather
than instantiating its own client. Auth headers and error handling live
in exactly one place; domain code never touches a transport directly.
This holds regardless of which protocol `ApiSupport` wraps — the
reference implementation uses REST (`httpx`), but a GraphQL-backed
`ApiSupport` gets the identical benefit.

**See:** [ADR 0001](decisions/0001-single-transport-abstraction.md).

## 5. Cache by lifetime tier, not by convenience

Auth tokens, generated entities, and static reference data expire at
different rates. One cache with one TTL either evicts auth tokens too
late (security risk) or static data too early (wasted API calls).
Three tiers, three TTLs. In the reference flow, one cached login
serves every run for a user (10 concurrent runs → 1 login, in the tests) and the
product catalog is fetched once.

**See:** [ADR 0005](decisions/0005-tiered-ttl-cache.md).

## 6. The QEP Service should be independently runnable, not a test-only mock

The QEP Service is a real deployable FastAPI app with its own
Swagger docs, health check, and Docker image — not an in-process fixture
that only exists inside a test run. This lets any tool (CI, a teammate's
browser, another service) drive test-data setup, not just the test
runner. Because flows can take as long as their slowest dependency,
the service runs each one as a background job you start and poll —
which is also what lets ten orders take about as long as one.

**See:** [ADR 0002](decisions/0002-service-as-separate-deployable.md),
[ADR 0010](decisions/0010-flows-run-as-background-jobs.md).

## 7. Scope stateful objects to one run or test

A single global `MainFlow` shared across runs risks leaking an auth
token from one caller into another. The QEP Service creates a fresh
`MainFlow` per job, and the `api` fixture creates a fresh `MainApi`
per test (clearing its token on teardown). Construction is cheap, so
isolation wins over reuse — and what *should* be shared (a login, a
catalog) is shared explicitly through the caches.

**See:** [ADR 0007](decisions/0007-mainflow-per-run.md).

## 8. Treat request definitions as data, not code

A `{Domain}Payload` method returns a plain `Payload(method, path, json,
params)` — a dict-shaped description of the request, not a network call.
It can be unit-tested and diffed without touching a live backend, and a
non-Python teammate can read exactly what's being sent over the wire. A
GraphQL-backed version of this principle looks like `.graphql` query
files loaded at runtime — same idea, different file format.

**See:** [`guides/api-client-guide.md`](guides/api-client-guide.md).

## 9. Factories generate data, fixtures manage lifecycle — don't conflate the two

`BaseFactory` only knows how to produce a realistic entity (via Faker).
It has no opinion on setup/teardown timing. pytest fixtures
own scope and cleanup. Mixing the two makes factories harder to reuse
outside of tests (e.g. from the QEP Service).

**See:** [`guides/service-guide.md`](guides/service-guide.md).
