# QEP — a reference architecture for test-data and workflow services

**QEP (Quality Engineering Platform)** shows how to build the part of a
quality-engineering platform that almost every team ends up building
alone: a service that creates realistic test data by driving your
system's real business workflows end to end — many steps, slow
dependencies, background processing — with one call instead of an
afternoon in Postman.

It is a **reference architecture**: principles, decision records,
diagrams, guides, and a runnable implementation you copy and adapt.
It is not a framework or a package you install.

Created by Yurii Serdiuk at Converge. Copyright © 2026 Converge Inc.,
released as open source under the [MIT License](LICENSE).

---

## The problem

A realistic test scenario is rarely one API call. Getting one order
ready for testing in the bundled demo system means logging in, creating
a customer, adding two addresses and a payment method, loading the
catalog, creating the order, adding each item, applying a promotion,
submitting it, then waiting on a risk check, a payment authorization,
inventory, an invoice, packing and shipping, and delivery — 16 steps,
where every request needs ids from the ones before it and five of them
finish in the background.

By hand, that is a quarter of an hour of copying ids between requests
and re-sending GETs until a status changes — **for one order, one at a
time**. Automated tests made *running* a test cheap; they didn't make
*setting one up* cheap.

## What QEP gives you

```python
order = service.orders.run_lifecycle()                    # all 16 steps
order = service.orders.run_lifecycle(stop="SubmitOrder")  # ready for manual testing
order = service.orders.run_lifecycle(order_id="ord_7")    # continue an existing order
jobs = service.orders.run_batch(10)                       # 10 orders, ~the time of one
```

Measured on the bundled demo backend (`tests/api/test_jobs.py` and a
`realistic`-profile run):

| Demo profile | 1 order | Orders at once | Same orders one by one |
|---|---|---|---|
| `fast` | 10.3 s | 5 orders: **11.3 s** | ~52 s |
| `realistic` | 13.8–15.8 min | 10 orders: **15.8 min** | ~148 min |

QEP doesn't make a slow dependency faster — no tool can. The win is
that it waits on many of them at once, and that one call replaces the
manual chain of requests. Your numbers will depend on your system;
the demo exists so you can reproduce these.

## Who it's for

- **SDETs and automation engineers** who need realistic, multi-step
  test data on demand and want a proven shape for the code.
- **QA and engineering leads** deciding how their team should build
  that tooling — the [decision records](decisions/) say what each
  choice costs, not just what it is.

It assumes you can read Python and know how your backend's API works.
The reference implementation needs Python 3.11 or newer; CI tests
3.11 and 3.12.

## What's in scope — and what isn't

QEP covers the **test-data and workflow layer** of a quality-engineering
platform: generating data, driving it through your real API, running
any slice of a workflow, resuming a half-finished entity, and doing
that for many entities at once.

Reporting, dashboards, test-case management and test execution
scheduling are out of scope. Every team builds those differently;
QEP's job records (`GET /api/jobs`) and the pipeline's step events are
the hooks to build them on.

---

## The patterns

1. **API testing layer** — per area of your API (Auth, Orders,
   Payments, …) exactly two classes: an `{Area}Payload` that builds
   requests as plain data, and an `{Area}API` that sends them through
   one shared client. An `is_neg=True` flag returns the error body
   instead of raising, so negative tests read like positive ones.
   [ADR 0001](decisions/0001-single-transport-abstraction.md),
   [0003](decisions/0003-is-neg-negative-test-mode.md),
   [0006](decisions/0006-payload-api-split.md)
2. **QEP Service** — a separately deployable FastAPI service that runs
   workflows as **background jobs**: start one (or a batch), poll its
   progress step by step, get the result — however long the workflow
   takes. A Python SDK makes that one call from a test.
   [ADR 0002](decisions/0002-service-as-separate-deployable.md),
   [0010](decisions/0010-flows-run-as-background-jobs.md)
3. **Command pipeline** — a workflow is an ordered list of commands
   that share one model. Run any `start`/`stop` slice; **resume an
   existing entity** from its real state on the backend; every step
   declares what it `requires` and `produces`, so an impossible slice
   fails before it touches your system.
   [ADR 0004](decisions/0004-resumable-command-pipeline.md),
   [0009](decisions/0009-resume-from-entity-state.md)
4. **Caching by lifetime** — one login serves every run for a user
   (10 concurrent runs → 1 login, in the tests); reference data is
   fetched once.
   [ADR 0005](decisions/0005-tiered-ttl-cache.md)

---

## Try it

With Docker, from `templates/` — starts the demo backend, the QEP
Service, and the live tests:

```bash
cd templates
docker compose run --rm test
```

Without Docker, from `templates/` (three terminals; needs Python 3.11
or newer):

```bash
pip install -r requirements-dev.txt
make demo-backend         # 1: the system under test, :8000
make service-local        # 2: the QEP Service, :5000 (Swagger at /docs)
make test-api             # 3: live tests through both
```

Feel the real wait with `make demo-backend-realistic` (~15 minutes per
order), or make a step fail with `DEMO_FAIL_STEP=authorize_payment` and
resume the order from the error. Offline tiers need no servers:
`make test-unit` and `make test-integration`. Details:
[`templates/README.md`](templates/README.md).

---

## How QEP relates to tools you may already use

Most of these complement QEP rather than replace it.

| Tool | What it's for | Overlap with QEP | Using them together |
|---|---|---|---|
| **Faker, factory_boy** | Generating realistic values and model objects in-process | QEP's factories use Faker | Keep using them inside factories; QEP adds the API calls, ordering, waiting and resume around the data they generate |
| **pytest fixtures / `conftest.py`** | Setup and teardown inside one test process | Both prepare data for tests | Fixtures call the QEP SDK. The service makes the same setup available outside pytest — to manual testers, other languages, CI jobs — and runs it concurrently |
| **Postman collections + Newman** | Sending sequences of requests, chaining values between them | The closest overlap: both automate a chain of API calls | Postman stays great for exploring an API. Once a chain is repeated daily, QEP gives it typed models, validated slices, polling, resume and concurrency |
| **Testcontainers** | Starting real dependencies (databases, brokers) for tests | None — different layer | Testcontainers starts the system; QEP fills it with valid data |
| **Pact and contract testing** | Checking that a consumer and a provider agree on an API | None — different question | Contracts check the API's shape; QEP exercises its behaviour across a workflow |
| **Temporal, Airflow, AWS Step Functions** | Durable workflow orchestration for production systems | Step ordering, retries, resuming | QEP's pipeline is in-process and test-focused on purpose. If test runs must survive crashes, ADR 0010 names a workflow engine as the upgrade path for executing jobs |
| **Test-data management platforms** (database subsetting, masking, synthetic data) | Provisioning data directly at the database level | Both provide test data | QEP creates data through your public API, so it is valid by construction and exercises real business rules; database-level tools are better for large volumes and for data your API can't create |

**When QEP is the wrong tool:** your test setup is one or two calls; a
database seed script is enough and bypassing business rules is safe;
or your backend can't report an entity's progress, which resume relies
on.

---

## Running it safely

QEP writes real data to whatever system `API_URL` points at. The
choices below belong to each team and company; this reference
implementation doesn't make them for you, but here is what to weigh.

**Which environments to run it against.** Where QEP may run —
development, QA, staging, or production — is your decision. Some teams
run synthetic flows in production on purpose, for example as
end-to-end monitoring; many keep test-data creation out of production
entirely. Before pointing it at production, consider:

- **Side effects** — emails, notifications, payment authorizations and
  calls to third parties that a run would trigger for real.
- **Telling test data apart** — whether test records are clearly
  marked and excluded from reporting, billing and analytics.
- **Cleanup** — how the data gets removed (see below).
- **Load and limits** — a batch of 100 runs is 100 times the traffic.
- **Approval** — who signs off, and how it's audited.

If you decide some environments are off-limits, enforce it in code —
for example, refuse to start when `ENV=prod` or when `API_URL` isn't on
an allow-list of hosts — rather than relying on documentation. This
example has no such guard.

**Access to the QEP Service.** This example has no authentication: any
caller that can reach its port can start jobs, and those jobs run with
the configured `QEP_API_*` credentials. Error responses also include
the error message, to help testers debug. For anything beyond your own
machine we recommend at least a private network, and for a shared
service an API key or single sign-on in front of it (in the app, or at
a reverse proxy or gateway). Decide too whether callers should see
error details or only the `trace_id`.

**Credentials.** The committed `QEP_API_USERNAME` / `QEP_API_PASSWORD`
are the demo backend's public test login. For a real system, use
dedicated test accounts with the least access they need, kept in an
untracked `.env.{ENV}` file or a secrets manager.

**Test data accumulates.** Every run leaves a customer and an order
behind, and nothing in this example deletes them — on a shared
environment, a hundred runs a day adds up. Common strategies:

- **Mark it.** QEP's generated customers use `@example.test` emails
  (a domain reserved for testing), so its data is easy to find; add
  your own marker if your system has a better field for it.
- **Clean up on a schedule.** A periodic job that removes marked
  records older than a few days.
- **Clean up per run.** Add a final step to the flow that cancels or
  deletes what the run created, if your API supports it.
- **Reset the environment.** Rebuild or restore it from a snapshot
  nightly, or create short-lived environments per test cycle.

---

## Repository map

| Part | What it answers | Start here |
|---|---|---|
| **[Principles](principles.md)** | What values drove every design choice? | Read first — the lens for everything else |
| **[Decisions](decisions/)** | Why this approach and not the obvious alternative? | When you're tempted to deviate from a pattern |
| **[Diagrams](diagrams/)** | How do requests and jobs actually flow? | When you need the mental model, not prose |
| **[Guides](guides/)** | How do I extend this for my own domain? | When you're about to write code |
| **[Templates](templates/)** | What does working code following all of the above look like? | Copy it as your starting point |
| **[Demo backend](demo_backend/)** | What system does the reference implementation drive? | Swap it for yours via `API_URL` |
| **[Examples](examples/)** | How does this port to another stack? | If Python/FastAPI isn't your stack |

**Reading order** — *evaluating:* this page → `principles.md` → the
[system overview](diagrams/system-overview.md) and
[job lifecycle](diagrams/job-lifecycle.md) diagrams → the ADRs whose
trade-offs worry you. *Implementing:* `guides/` → copy `templates/` →
check `decisions/` before deviating. *Porting:*
`examples/typescript-port.md`, then `principles.md`.

---

## Adopting it for your own system

| In this repository | You bring |
|---|---|
| The demo backend and its six areas (Auth, Customers, Catalog, Orders, Payments, Fulfilment) | Your own backend (`API_URL`) and areas — one Payload + API class each |
| The 16-step order lifecycle | Your own workflows, as lists of `BaseCommand`s with `requires` / `produces` / `is_done` |
| `order_resume.py`, rebuilding an order from the backend | A loader for each entity you want to resume |
| The username as the cache key | Your own role or user-type model |
| REST in `api_support.py` | A GraphQL or gRPC client if that's your backend — same split, different transport |
| In-memory jobs | A shared job store or task queue if you run several replicas ([ADR 0010](decisions/0010-flows-run-as-background-jobs.md)) |

Nothing in `core/` is coupled to a business domain — that's the point.
What exists and what's deliberately not done yet:
[`STATUS.md`](STATUS.md).

---

## Maintenance and support

QEP is a reference architecture, maintained on a best-effort basis.
Issues and pull requests are welcome (see
[`CONTRIBUTING.md`](CONTRIBUTING.md); security problems go through
[`SECURITY.md`](SECURITY.md)), but there is no support
commitment, release schedule or compatibility promise: the intended
use is to copy it, adapt it to your system, and own your copy.

## How it was built

QEP was designed and written by Yurii Serdiuk with AI assistance
(Claude, by Anthropic) for drafting code, tests and documentation,
under the author's direction and review. The test suite — unit,
integration and live tests, run in CI — is what the behaviour
described here rests on.

## License

Copyright © 2026 Converge Inc. QEP is released under the
[MIT License](LICENSE): you may use, copy, modify and distribute it,
provided the copyright notice and license text are kept in copies of
the software.
