# QEP Reference Implementation

The runnable part of [QEP, a reference architecture for test-data and
workflow services](../README.md). It drives a realistic 16-step order lifecycle
on the [QEP Demo Backend](../demo_backend/README.md) using three
patterns:

1. **API Testing Layer** — one `{Area}Payload` class and one `{Area}API`
   class per area (Auth, Customers, Catalog, Orders, Payments,
   Fulfilment) on a shared `httpx` client, with `is_neg` mode for clean
   negative tests.
2. **QEP Service** — a FastAPI service that runs multi-step setup
   flows as background jobs (start, poll, run many at once), plus a
   Python SDK tests use to call it.
3. **Command Pipeline** — the flow is a list of commands sharing one
   model; run any `start`/`stop` slice of it.

One call replaces the whole manual Postman session:

```python
order = service.orders.run_lifecycle()  # all 16 steps
assert order.status == "DELIVERED"

order = service.orders.run_lifecycle(stop="SubmitOrder")  # a slice
jobs = service.orders.run_batch(10)  # 10 orders, ~the time of one
```

---

## Quick Start

### Local

Needs Python 3.11 or newer (CI tests 3.11 and 3.12). Three
terminals, from this directory:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime deps + ruff

make demo-backend       # terminal 1: system under test on :8000 (fast)
make service-local      # terminal 2: QEP Service on :5000 (hot reload)
make test-api           # terminal 3: live tests through both
```

Then open `http://localhost:5000/docs`, run `POST
/api/orders/lifecycle/jobs` with `{}`, and poll the returned job at
`GET /api/jobs/{id}` to watch it walk through the 16 steps.

No servers needed for the offline tiers:

```bash
make lint               # ruff check + format check
make test-unit          # unit tests, no network
make test-integration   # real 16-step flow vs. the demo backend, in-process
```

To feel the real-world wait, run `make demo-backend-realistic` instead:
about 15 minutes per order — and a batch of 10 takes about as long.

### Docker

```bash
# Demo backend + QEP Service + test runner. Uses config/.env.example;
# an optional .env.${ENV} overrides it.
docker compose run --rm test

# Just the services (backend on :8000, QEP Service on :5000)
docker compose up qep-service

# A specific test, or the demo backend on another profile
TEST_NAME="delivered" docker compose run --rm test
DEMO_PROFILE=realistic docker compose up qep-service

# Inject a failure into the backend (see demo_backend/README.md)
DEMO_FAIL_STEP=authorize_payment docker compose up qep-service
```

---

## The order lifecycle flow

`service/flow/order_flow.py` lists 16 commands; their implementations
live in `service/flow/steps/`, split by area:

| # | Step | Area | Kind |
|---|---|---|---|
| 1 | `Login` | Auth | sync |
| 2–5 | `CreateCustomer`, `AddShippingAddress`, `AddBillingAddress`, `AddPaymentMethod` | Customers | sync |
| 6 | `LoadCatalog` | Catalog | sync |
| 7–10 | `CreateOrder`, `AddItems` (one call per item), `ApplyPromotion` (skipped if no code), `SubmitOrder` | Orders | sync |
| 11 | `RiskCheck` | Payments | **background — polled** |
| 12 | `AuthorizePayment` | Payments | sync, slow |
| 13 | `ReserveInventory` | Fulfilment | **background — polled** |
| 14 | `GenerateInvoice` | Payments | **background — polled** |
| 15 | `PackAndShip` | Fulfilment | **background — polled** |
| 16 | `ConfirmDelivery` | Fulfilment | **background — polled** |

**How the pieces fit:**

- `OrderLifecycleFactory` generates every input up front (customer,
  both addresses, payment method type) from `OrderLifecycleParams`.
- Each command reads earlier output from the shared `OrderLifecycle`
  model (`customer_id`, `order_id`, …) and writes its own back, so a
  stopped or failed run shows exactly how far it got.
- Background steps start the work, then call `wait_for_order(...)`
  (`service/flow/steps/common.py`), which polls through the generic
  `poll_until` helper in `core/commands/polling.py` and fails fast with
  `FlowStepError` if the backend reports an error.

**Request params** (`POST /api/orders/lifecycle/jobs`, all optional):

| Field | Default | Meaning |
|---|---|---|
| `item_count` | `2` | Products to add (1–8), each as its own call |
| `promotion_code` | `"WELCOME10"` | `null` skips `ApplyPromotion` |
| `payment_method_type` | `"invoice"` | `invoice`, `wallet`, `bank_transfer` |
| `start` / `stop` | — | Run only a slice, by step name |
| `order_id` | — | Resume this existing order instead of creating one |

The finished job's `result` is the `OrderLifecycle` model with every
id the run produced. Credentials are excluded from it.

**Errors:** an impossible request (unknown step name, `stop` before
`start`) is a `422` before any job starts. A step that fails marks
the job `failed` with `failed_step`, `error`, and `result` = the
partial model; the SDK's `run_lifecycle` raises that as
`FlowFailedError`. A step whose inputs are missing fails the job the
same way, with a message naming the fields.

---

## Structure

```
templates/
├── app.py                        # QEP Service entry point
├── api_client/
│   ├── payloads/                 # {Area}Payload — one method per endpoint
│   ├── api_requests/             # {Area}API — one method per endpoint
│   └── api_support.py            # Shared REST client (don't extend)
├── core/
│   ├── commands/                 # BaseCommand, CommandPipeline, BaseFlow, polling
│   ├── factories/                # Customer, Address, OrderItem, OrderLifecycle
│   ├── cache/                    # AuthCache, EntityCache, StaticCache
│   └── models/                   # BaseEntity + auth, customer, product, order
├── service/                      # QEP Service (FastAPI)
│   ├── routes/                   # order_routes.py (jobs), job_routes.py, ...
│   ├── jobs/                     # JobManager — background runs
│   ├── flow/                     # order_flow.py + steps/ (by area)
│   └── sdk/                      # Python SDK tests use to call it
├── src/                          # MainApi, MainFlow, env, logger
├── tests/                        # core/, integration/, api/
├── config/.env.example           # defaults (loaded by app.py and tests)
└── Makefile
```

Step-by-step extension guides:
[`guides/api-client-guide.md`](../guides/api-client-guide.md) (a new
endpoint or area) and [`guides/service-guide.md`](../guides/service-guide.md)
(a new QEP Service route + SDK method).

---

## Adding an endpoint to an existing area

One method in each of the area's two classes — no new files:

```python
# api_client/payloads/order_payload.py
class OrderPayload:
    @staticmethod
    def cancel_order(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/cancel")


# api_client/api_requests/order_api.py
class OrderAPI:
    async def cancel_order(self, order_id: str, is_neg: bool = False):
        return await self._rest(self._payload.cancel_order(order_id), is_neg)
```

A new *area* gets its own pair of classes, registered once in
`src/main_api.py` (`self.invoices = InvoiceAPI(self._api_client)`).

## Adding a step to the flow

```python
# service/flow/steps/order_steps.py
class CancelOrder(BaseCommand):
    step_name = "CancelOrder"

    async def execute(self, client: "MainApi", model: OrderLifecycle):
        apply_order(model, await client.orders.cancel_order(model.order_id))
```

Then add `CancelOrder()` to `OrderLifecycleFlow.get_commands()` at the
right position. For a background step, start it and then
`await wait_for_order(client, model.order_id, "<TARGET>", self.step_name)`.

---

## Jobs: start, poll, run many at once

The QEP Service never runs a flow inside one HTTP request — a realistic
order takes ~15 minutes. Every run is a background job:

```python
# Start and wait — reads like a function call, however long it takes
order = service.orders.run_lifecycle()

# Or start, do other things, and check in
job = service.orders.start_lifecycle(stop="SubmitOrder")
job = service.jobs.fetch(job.id)  # status, current_step, completed_steps
job = service.jobs.wait(job.id, on_update=lambda j: print(j.current_step))

# Many independent orders at once — about as long as one
jobs = service.orders.run_batch(10)
order_ids = [j.result["order_id"] for j in jobs]
```

Over HTTP: `POST /api/orders/lifecycle/jobs` (body: the params below)
and `POST /api/orders/lifecycle/jobs/batch` (`{"count": N, "params":
{...}}`) return `202` with the job; poll `GET /api/jobs/{id}`, or list
with `GET /api/jobs?status=running`. A job is `queued` → `running` →
`succeeded` | `failed`; at most `QEP_MAX_CONCURRENT_FLOWS` run at once.

**Measured on the demo backend** (`tests/api/test_jobs.py`, `fast`
profile): 1 order 10.3 s, 5 concurrent orders 11.3 s — about 52 s one
by one. Concurrency, not per-step speed, is where the time goes: QEP
can't make a slow dependency faster, but it can wait on many at once.
On the `realistic` profile (`make demo-backend-realistic`), 10 orders
started at once with `run_batch(10)` each took 13.8–15.8 minutes and
all 10 were delivered after **15.8 minutes** of wall-clock time — about
148 minutes back to back.

Jobs live in the QEP Service's memory; see
[ADR 0010](../decisions/0010-flows-run-as-background-jobs.md) for the
trade-off and the upgrade path to a shared store or a task queue.

**Caches across runs.** The `Login` step reuses one cached login per
user (10 concurrent runs → 1 login in the tests; a token the backend no longer
accepts is replaced automatically) and `LoadCatalog` fetches the
product list once. See [ADR 0005](../decisions/0005-tiered-ttl-cache.md).

---

## Resuming an existing order

Pass `order_id` and QEP continues that order from wherever it is:

```python
submitted = service.orders.run_lifecycle(stop="SubmitOrder")
# ... manual testing on the submitted order ...
delivered = service.orders.run_lifecycle(order_id=submitted.order_id)
```

QEP logs in, loads the order and its customer from the backend,
rebuilds the full `OrderLifecycle` model, and skips every step whose
`is_done` says its effect already exists. If the order is caught in
the middle of a background step (say `RISK_REVIEW`), that step waits for
it instead of starting it again. `stop` still applies; an explicit
`start` turns the skipping off. See
[ADR 0009](../decisions/0009-resume-from-entity-state.md) and the
[resume diagram](../diagrams/resume-flow.md).

**After a failure**, the error tells you how to get back in:

```python
from core.exceptions import FlowFailedError

try:
    service.orders.run_lifecycle()
except FlowFailedError as error:
    print(error.step)  # "AuthorizePayment"
    order_id = error.model["order_id"]  # the order as it was left

service.orders.run_lifecycle(order_id=order_id)  # finish it
```

Try it end to end: start the demo backend with
`DEMO_FAIL_STEP=authorize_payment` (fails once per order), run the
flow, then resume with the order id from the error.

**Step contracts.** Every command declares what it needs and what it
leaves behind, and the pipeline enforces both:

```python
class SubmitOrder(BaseCommand):
    step_name = "SubmitOrder"
    requires = ("order_id", "items")  # checked before it runs
    produces = ("status",)  # checked after it returns

    def is_done(self, client, model) -> bool:  # used when resuming
        return reached(model, "SUBMITTED")
```

So `start="SubmitOrder"` on a fresh model fails immediately with
`SubmitOrder requires order_id, items, which are not set` (HTTP 422
from the QEP Service) instead of sending `None` to the backend.

---

## Negative tests

Every `{Area}API` method takes `is_neg=True` and returns the error body
instead of raising:

```python
error = await api.auth.login("qa_user", "wrong", is_neg=True)
assert error == {"message": "Invalid credentials"}

error = await api.payments.authorize_payment(draft_id, is_neg=True)
assert error["expected"] == ["RISK_APPROVED"]  # 409: wrong state
```

If the error body isn't JSON, `is_neg` returns `{"status_code": ...,
"text": ...}`. Network failures always raise `ResponseException`, even
with `is_neg=True`. Without `is_neg`, errors raise `ResponseException`
including the backend's message.

---

## Environment Setup

Resolution order (first wins): exported shell variables →
`.env.{ENV}` in this directory → `config/.env.example`. See
`src/env.py`.

| Variable | Default | Description |
|----------|---------|-------------|
| `ENV` | `dev` | Picks the `.env.{ENV}` override file |
| `API_URL` | `http://localhost:8000` | Backend under test (the demo backend) |
| `QEP_API_USERNAME` / `QEP_API_PASSWORD` | demo values | Test login for the backend |
| `QEP_SERVICE_URL` | `http://localhost:5000` | QEP Service URL (SDK side) |
| `QEP_SERVICE_PORT` | `5000` | Port the QEP Service listens on |
| `QEP_SERVICE_TIMEOUT_SECONDS` | `30` | SDK timeout per HTTP call (all calls are short) |
| `QEP_MAX_CONCURRENT_FLOWS` | `20` | Jobs running at once; the rest queue |
| `QEP_JOB_TTL_SECONDS` | `3600` | How long finished jobs are kept |
| `QEP_JOB_POLL_INTERVAL_SECONDS` | `0.5` | How often the SDK polls a job |
| `QEP_JOB_WAIT_TIMEOUT_SECONDS` | `1800` | SDK gives up waiting on a job after this |
| `QEP_POLL_INTERVAL_SECONDS` | `0.5` | How often background steps are polled |
| `QEP_POLL_TIMEOUT_SECONDS` | `900` | Give up on a background step after this |
| `LOG_LEVEL` | `INFO` | Logging level |
| `RELOAD_APP` | `false` | Set to `true` for hot reload |

The committed `QEP_API_*` values are the demo backend's public test
login. For a real backend, put real test credentials in an untracked
`.env.{ENV}` or a secrets manager.

Before pointing `API_URL` at a shared or production system, read
"Running it safely" in the [QEP README](../README.md): which
environments to allow, authentication for the QEP Service (not included
here), and cleaning up the test data each run leaves behind.

---

## Test tiers

| Tier | Command | Needs | Covers |
|---|---|---|---|
| Unit — `tests/unit/` | `make test-unit` | nothing | payloads, `ApiSupport` (`is_neg`, errors, via `httpx.MockTransport`), pipeline, polling, factories, caches, `JobManager`, QEP Service routes + SDK |
| Integration — `tests/integration/` | `make test-integration` | `../demo_backend` on disk | the full flow, slices, promotions, injected failures, resuming (after failures, mid-background-step, finished orders), `is_neg` 409s, concurrent flows, jobs running the real flow, login and catalog caching — in-process via `httpx.ASGITransport` |
| Live — `tests/api/` (marker `live`) | `make test-api` | demo backend + QEP Service running | the SDK → QEP Service → backend path over real HTTP, job progress, and the batch-vs-single timing |

CI runs all three on every pull request. Skip live tests locally with
`pytest -m "not live"`.

---

## Documentation

- [QEP README](../README.md) — what QEP is, comparison, reading order
- [Principles](../principles.md)
- [Architecture Decisions](../decisions/)
- [Diagrams](../diagrams/)
- [API Client Guide](../guides/api-client-guide.md)
- [QEP Service Guide](../guides/service-guide.md)
- [Demo Backend](../demo_backend/README.md)
