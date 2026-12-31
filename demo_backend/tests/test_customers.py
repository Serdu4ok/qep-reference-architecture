import pytest

from demo_backend.tests.helpers import new_customer

ADDRESS = {
    "type": "shipping",
    "line1": "1 Test Street",
    "city": "Testville",
    "postal_code": "12345",
    "country": "US",
}


def test_customer_collects_addresses_and_payment_methods(api):
    customer = new_customer(api, email="ada@example.test")

    assert customer["id"].startswith("cus_")
    assert sorted(a["type"] for a in customer["addresses"]) == [
        "billing",
        "shipping",
    ]
    assert customer["payment_methods"][0]["type"] == "invoice"


def test_duplicate_email_is_rejected_case_insensitively(api):
    new_customer(api, email="dup@example.test")

    response = api.post(
        "/customers",
        json={
            "first_name": "B",
            "last_name": "C",
            "email": "DUP@example.test",
        },
    )

    assert response.status_code == 409
    assert response.json()["message"] == (
        "Customer with this email already exists"
    )


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/customers", {"first_name": "A", "last_name": "B", "email": "x"}),
        ("/customers/{cid}/addresses", {**ADDRESS, "country": "usa"}),
        ("/customers/{cid}/addresses", {**ADDRESS, "type": "office"}),
        (
            "/customers/{cid}/payment-methods",
            {"type": "card", "label": "4111 1111 1111 1111"},
        ),
    ],
)
def test_invalid_bodies_are_422(api, path, body):
    cid = new_customer(api)["id"]

    response = api.post(path.format(cid=cid), json=body)

    assert response.status_code == 422


def test_unknown_customer_is_404(api):
    response = api.post("/customers/cus_999/addresses", json=ADDRESS)

    assert response.status_code == 404
    assert response.json()["message"] == "Customer cus_999 not found"
