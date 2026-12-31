"""Builders that do what a manual tester would click through."""

import itertools

from fastapi.testclient import TestClient

_emails = itertools.count(1)

# Post-DRAFT steps in lifecycle order: (path, expected HTTP status).
LIFECYCLE: tuple[tuple[str, int], ...] = (
    ("submit", 200),
    ("risk-check", 202),
    ("payment/authorize", 200),
    ("inventory/reservation", 202),
    ("invoice", 202),
    ("shipment", 202),
    ("delivery", 202),
)


def expect(response, status: int) -> dict:
    assert response.status_code == status, response.text
    return response.json() if response.content else {}


def new_customer(api: TestClient, email: str | None = None) -> dict:
    """Customer + shipping address + billing address + payment method."""
    email = email or f"buyer{next(_emails)}@example.test"
    customer = expect(
        api.post(
            "/customers",
            json={"first_name": "Ada", "last_name": "Byte", "email": email},
        ),
        201,
    )
    cid = customer["id"]
    for kind in ("shipping", "billing"):
        expect(
            api.post(
                f"/customers/{cid}/addresses",
                json={
                    "type": kind,
                    "line1": "1 Test Street",
                    "city": "Testville",
                    "postal_code": "12345",
                    "country": "US",
                },
            ),
            201,
        )
    expect(
        api.post(
            f"/customers/{cid}/payment-methods",
            json={"type": "invoice", "label": "Net 30"},
        ),
        201,
    )
    return expect(api.get(f"/customers/{cid}"), 200)


def order_body(customer: dict) -> dict:
    by_type = {a["type"]: a["id"] for a in customer["addresses"]}
    return {
        "customer_id": customer["id"],
        "shipping_address_id": by_type["shipping"],
        "billing_address_id": by_type["billing"],
        "payment_method_id": customer["payment_methods"][0]["id"],
    }


def new_order(
    api: TestClient, items: tuple[tuple[str, int], ...] = (("prd_1", 2),)
) -> dict:
    """A DRAFT order with items, for a fresh customer."""
    order = expect(api.post("/orders", json=order_body(new_customer(api))), 201)
    for product_id, quantity in items:
        order = expect(
            api.post(
                f"/orders/{order['id']}/items",
                json={"product_id": product_id, "quantity": quantity},
            ),
            200,
        )
    return order


def get_order(api: TestClient, order_id: str) -> dict:
    return expect(api.get(f"/orders/{order_id}"), 200)


def step(api: TestClient, order_id: str, path: str, status: int) -> dict:
    return expect(api.post(f"/orders/{order_id}/{path}"), status)
