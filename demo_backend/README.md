# QEP Demo Backend

A fake order-fulfilment system that QEP tests against. It is the
**system under test**, not part of the template you copy: it exists so
the reference architecture has something realistic to drive.

It reproduces what makes test-data setup painful in real systems:

- **Many dependent steps.** 16 steps across 6 areas, from login to
  delivery, where every step needs ids produced by earlier ones.
- **Slow downstream calls.** Every step waits as long as a real
  dependency might (see [Timing profiles](#timing-profiles)).
- **Background processing.** Five steps return `202 Accepted` and
  finish later; you have to poll `GET /orders/{id}` until `pending`
  clears.
- **Strict state transitions.** Running a step out of order returns
  `409` with the current and expected statuses.
- **Injectable failures.** Make any step fail once (so a retry or
  resume succeeds) or always.

All state is in memory and resets on restart.

## Run it

Needs Python 3.11 or newer. From this directory:

```bash
pip install -r requirements-dev.txt
make run              # fast profile, http://localhost:8000/docs
make run-realistic    # ~15 minutes per order
make test             # 50 offline tests, no waiting (fake clock)
```

Or with Docker:

```bash
make docker-build
make docker-run       # fast profile on :8000
```

Demo login: `qa_user` / `qa_password` (override with `DEMO_USERNAME` /
`DEMO_PASSWORD`). These are public demo defaults for a local fake
service; a real system should never ship default credentials.

## The order lifecycle

```
DRAFT ─submit─► SUBMITTED ─risk-check─► RISK_REVIEW ─► RISK_APPROVED
  ─authorize─► PAYMENT_AUTHORIZED ─reserve─► INVENTORY_RESERVING
  ─► INVENTORY_RESERVED ─invoice─► INVOICING ─► INVOICED
  ─shipment─► PACKING ─► PACKED ─► SHIPPED ─delivery─► OUT_FOR_DELIVERY
  ─► DELIVERED
```

| # | Step | Endpoint | Kind | Realistic delay | Needs |
|---|---|---|---|---|---|
| 1 | Login | `POST /auth/login` | sync | 1 s | — |
| 2 | Create customer | `POST /customers` | sync | 5 s | token |
| 3 | Shipping address | `POST /customers/{id}/addresses` | sync | 10 s | customer id |
| 4 | Billing address | `POST /customers/{id}/addresses` | sync | 10 s | customer id |
| 5 | Payment method | `POST /customers/{id}/payment-methods` | sync | 15 s | customer id |
| 6 | Load catalog | `GET /catalog/products` | sync | 2 s | token |
| 7 | Create order | `POST /orders` | sync | 5 s | customer, address, method ids |
| 8 | Add items | `POST /orders/{id}/items` | sync, per item | 5 s each | order id, product ids |
| 9 | Apply promotion | `POST /orders/{id}/promotion` | sync | 5 s | order id |
| 10 | Submit | `POST /orders/{id}/submit` | sync | 5 s | `DRAFT` with items |
| 11 | Risk check | `POST /orders/{id}/risk-check` | **background** | 90 s | `SUBMITTED` |
| 12 | Authorize payment | `POST /orders/{id}/payment/authorize` | sync | 20 s | `RISK_APPROVED` |
| 13 | Reserve inventory | `POST /orders/{id}/inventory/reservation` | **background** | 120 s | `PAYMENT_AUTHORIZED` |
| 14 | Generate invoice | `POST /orders/{id}/invoice` | **background** | 90 s | `INVENTORY_RESERVED` |
| 15 | Pack and ship | `POST /orders/{id}/shipment` | **background** | 360 s | `INVOICED` |
| 16 | Deliver | `POST /orders/{id}/delivery` | **background** | 120 s | `SHIPPED` |

Promotion codes: `WELCOME10` (10%), `SPRING15` (15%); `WINTER5` is
expired (422), anything else is unknown (422). Payment methods are
types only (`invoice`, `wallet`, `bank_transfer`) — the backend never
accepts card numbers.

## Timing profiles

| `DEMO_PROFILE` | Delay scale | One full order |
|---|---|---|
| `realistic` | 1.0 | ~15 min (with ±20% jitter per step) |
| `fast` (default) | 0.01 | ~10 s |
| `instant` | 0 | no waiting |

Synchronous steps stay under 30 s even on `realistic`, so normal HTTP
client timeouts are enough; anything slower is a background step.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `DEMO_PROFILE` | `fast` | `realistic`, `fast`, or `instant` |
| `DEMO_DELAY_SCALE` | from profile | Override the delay multiplier |
| `DEMO_JITTER` | `0.2` (`0` on instant) | Random ± fraction per step |
| `DEMO_FAIL_STEP` | — | Step to fail, e.g. `authorize_payment`, `risk_check` |
| `DEMO_FAIL_MODE` | `once` | `once` per entity (retry succeeds) or `always` |
| `DEMO_TOKEN_TTL_MINUTES` | `60` | Access-token lifetime |
| `DEMO_PORT` | `8000` | Listen port |

Step names for `DEMO_FAIL_STEP`: `login`, `create_customer`,
`add_address`, `add_payment_method`, `list_products`, `create_order`,
`add_item`, `apply_promotion`, `submit_order`, `authorize_payment`,
`risk_check`, `reserve_inventory`, `generate_invoice`, `shipment`,
`delivery`. Invalid values stop the server at startup.

**How failures look:** a synchronous step returns `503` and the order
keeps its status with `last_error` set. A background step reverts the
order to the status it started from, with `last_error` set. Either way,
running the same step again continues the lifecycle.

## Error format

Every business error is `{"message": "...", ...details}`:

```json
{
  "message": "Cannot run authorize_payment: order ord_1 is DRAFT, expected RISK_APPROVED",
  "step": "authorize_payment",
  "status": "DRAFT",
  "expected": ["RISK_APPROVED"]
}
```

Request-body validation errors use FastAPI's standard `422 {"detail": [...]}`.

## Design notes

- **No real background tasks.** Starting a background step records
  timestamped milestones; every read of the order applies the ones
  that are due. That keeps hundreds of concurrent orders cheap, the
  behaviour deterministic, and tests instant (they move a fake clock).
- **Re-check after waiting.** Synchronous steps validate, wait, then
  validate again under a lock, so concurrent duplicate requests apply
  once and the rest get `409`.
