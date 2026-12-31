"""The full 16-step lifecycle, background timing, and failure injection."""

import asyncio
from datetime import datetime

import httpx
import pytest

from demo_backend.tests.conftest import REALISTIC_NO_JITTER, authenticate
from demo_backend.tests.helpers import (
    LIFECYCLE,
    get_order,
    new_order,
    step,
)


def parse_ts(value: str) -> datetime:
    # Normalise a trailing "Z" so the helper doesn't depend on how
    # each Python version parses ISO timestamps.
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def seconds_between(start: str, end: str) -> float:
    return (parse_ts(end) - parse_ts(start)).total_seconds()


def drive(api, clock, order_id: str, steps=LIFECYCLE) -> dict:
    """Run the given steps, waiting out each background step exactly."""
    for path, status in steps:
        order = step(api, order_id, path, status)
        if order.get("pending"):
            wait = seconds_between(
                order["pending"]["started_at"], order["pending"]["ready_at"]
            )
            clock.advance(wait)
    return get_order(api, order_id)


def drive_to_end(api, clock, order_id: str) -> dict:
    return drive(api, clock, order_id)


def test_happy_path_reaches_delivered(api, clock):
    order = new_order(api, items=(("prd_1", 2),))
    stock_before = api.app.state.store.products["prd_1"].stock

    order = drive_to_end(api, clock, order["id"])

    assert order["status"] == "DELIVERED"
    assert [h["status"] for h in order["history"]] == [
        "DRAFT",
        "SUBMITTED",
        "RISK_REVIEW",
        "RISK_APPROVED",
        "PAYMENT_AUTHORIZED",
        "INVENTORY_RESERVING",
        "INVENTORY_RESERVED",
        "INVOICING",
        "INVOICED",
        "PACKING",
        "PACKED",
        "SHIPPED",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]
    assert order["payment"]["authorized_amount"] == order["total"]
    assert order["payment"]["captured"] is True
    assert order["invoice_id"].startswith("inv_")
    assert order["tracking_number"].startswith("TRK")
    assert order["pending"] is None
    assert api.app.state.store.products["prd_1"].stock == stock_before - 2


def test_background_step_stays_pending_until_ready(make_client, clock):
    api = authenticate(make_client(**REALISTIC_NO_JITTER))
    order = new_order(api)
    step(api, order["id"], "submit", 200)

    started = step(api, order["id"], "risk-check", 202)
    clock.advance(89)
    still_running = get_order(api, order["id"])
    clock.advance(1)
    done = get_order(api, order["id"])

    assert started["status"] == "RISK_REVIEW"
    assert started["pending"]["step"] == "risk_check"
    assert still_running["status"] == "RISK_REVIEW"
    assert done["status"] == "RISK_APPROVED"
    assert done["pending"] is None
    assert done["risk_score"] is not None


def test_shipment_passes_through_packed(make_client, clock):
    api = authenticate(make_client(**REALISTIC_NO_JITTER))
    order = new_order(api)
    oid = order["id"]
    drive(api, clock, oid, LIFECYCLE[:5])

    step(api, oid, "shipment", 202)
    clock.advance(180)
    halfway = get_order(api, oid)
    clock.advance(180)
    shipped = get_order(api, oid)

    assert halfway["status"] == "PACKED"
    assert halfway["tracking_number"] is None
    assert shipped["status"] == "SHIPPED"
    assert shipped["tracking_number"] is not None


def test_running_background_step_cannot_be_started_again(api):
    order = new_order(api)
    step(api, order["id"], "submit", 200)
    step(api, order["id"], "risk-check", 202)

    response = api.post(f"/orders/{order['id']}/risk-check")

    assert response.status_code == 409
    assert response.json()["expected"] == ["SUBMITTED"]


def test_realistic_profile_takes_about_fifteen_minutes(make_client, clock):
    api = authenticate(make_client(**REALISTIC_NO_JITTER))
    started = clock.now

    order = new_order(api, items=(("prd_1", 1),))
    api.get("/catalog/products")
    api.post(f"/orders/{order['id']}/promotion", json={"code": "SPRING15"})
    order = drive_to_end(api, clock, order["id"])

    minutes = (clock.now - started) / 60
    assert order["status"] == "DELIVERED"
    assert 13 <= minutes <= 16, f"{minutes:.1f} min"


def test_background_failure_once_then_retry_succeeds(make_client, clock):
    api = authenticate(make_client(fail_step="risk_check"))
    order = new_order(api)
    oid = order["id"]
    step(api, oid, "submit", 200)

    step(api, oid, "risk-check", 202)
    failed = get_order(api, oid)
    step(api, oid, "risk-check", 202)
    retried = get_order(api, oid)

    assert failed["status"] == "SUBMITTED"
    assert failed["last_error"]["step"] == "risk_check"
    assert "Injected failure" in failed["last_error"]["message"]
    assert retried["status"] == "RISK_APPROVED"
    assert retried["last_error"] is None


def test_always_mode_keeps_failing(make_client):
    api = authenticate(
        make_client(fail_step="authorize_payment", fail_mode="always")
    )
    order = new_order(api)
    oid = order["id"]
    step(api, oid, "submit", 200)
    step(api, oid, "risk-check", 202)

    for _ in range(2):
        response = api.post(f"/orders/{oid}/payment/authorize")
        assert response.status_code == 503


def test_sync_failure_keeps_status_and_records_error(make_client):
    api = authenticate(make_client(fail_step="authorize_payment"))
    order = new_order(api)
    oid = order["id"]
    step(api, oid, "submit", 200)
    step(api, oid, "risk-check", 202)

    first = api.post(f"/orders/{oid}/payment/authorize")
    after_failure = get_order(api, oid)
    retried = step(api, oid, "payment/authorize", 200)

    assert first.status_code == 503
    assert first.json()["step"] == "authorize_payment"
    assert after_failure["status"] == "RISK_APPROVED"
    assert after_failure["last_error"]["step"] == "authorize_payment"
    assert retried["status"] == "PAYMENT_AUTHORIZED"
    assert retried["last_error"] is None


def test_injected_failure_on_customer_creation(make_client):
    api = authenticate(make_client(fail_step="create_customer"))
    body = {"first_name": "A", "last_name": "B", "email": "a@example.test"}

    assert api.post("/customers", json=body).status_code == 503
    assert api.post("/customers", json=body).status_code == 201


def test_insufficient_stock_blocks_reservation(api, clock):
    order = new_order(api, items=(("prd_4", 3),))
    oid = order["id"]
    for path, status in LIFECYCLE[:3]:
        step(api, oid, path, status)
    api.app.state.store.products["prd_4"].stock = 2

    response = api.post(f"/orders/{oid}/inventory/reservation")

    assert response.status_code == 409
    assert response.json()["available"] == 2


@pytest.mark.parametrize("attempts", [2, 5])
def test_concurrent_duplicate_steps_apply_once(make_client, attempts):
    """While one request "waits on a downstream", others re-check."""
    api = authenticate(make_client(**REALISTIC_NO_JITTER))
    order = new_order(api)
    oid = order["id"]
    step(api, oid, "submit", 200)
    step(api, oid, "risk-check", 202)
    api.app.state.store.plans[oid].due[0] = (
        0.0,
        api.app.state.store.plans[oid].due[0][1],
    )

    async def fire() -> list[int]:
        transport = httpx.ASGITransport(app=api.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://demo",
            headers=dict(api.headers),
        ) as client:
            responses = await asyncio.gather(
                *(
                    client.post(f"/orders/{oid}/payment/authorize")
                    for _ in range(attempts)
                )
            )
        return sorted(r.status_code for r in responses)

    codes = asyncio.run(fire())

    assert codes == [200] + [409] * (attempts - 1)
