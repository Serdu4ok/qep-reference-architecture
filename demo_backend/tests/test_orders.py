import pytest

from demo_backend.tests.helpers import (
    expect,
    new_customer,
    new_order,
    order_body,
    step,
)


def test_new_order_starts_in_draft(api):
    order = expect(api.post("/orders", json=order_body(new_customer(api))), 201)

    assert order["status"] == "DRAFT"
    assert [h["status"] for h in order["history"]] == ["DRAFT"]


@pytest.mark.parametrize(
    ("swap", "message"),
    [
        (
            {"shipping_address_id": "billing"},
            "shipping_address_id must be a shipping address of this customer",
        ),
        (
            {"payment_method_id": "other"},
            "payment_method_id must belong to this customer",
        ),
    ],
)
def test_order_references_must_belong_to_the_customer(api, swap, message):
    customer = new_customer(api)
    other = new_customer(api)
    body = order_body(customer)
    if "shipping_address_id" in swap:
        body["shipping_address_id"] = body["billing_address_id"]
    else:
        body["payment_method_id"] = order_body(other)["payment_method_id"]

    response = api.post("/orders", json=body)

    assert response.status_code == 422
    assert response.json()["message"] == message


def test_items_merge_and_totals_update(api):
    order = new_order(api, items=(("prd_1", 2), ("prd_7", 1), ("prd_1", 1)))

    lines = {i["product_id"]: i["quantity"] for i in order["items"]}
    assert lines == {"prd_1": 3, "prd_7": 1}
    assert order["subtotal"] == round(89.00 * 3 + 24.99, 2)
    assert order["total"] == order["subtotal"]


def test_quantity_limit_per_product(api):
    order = new_order(api, items=(("prd_1", 9),))

    response = api.post(
        f"/orders/{order['id']}/items",
        json={"product_id": "prd_1", "quantity": 2},
    )

    assert response.status_code == 422


def test_valid_promotion_discounts_the_total(api):
    order = new_order(api, items=(("prd_3", 1),))

    order = expect(
        api.post(
            f"/orders/{order['id']}/promotion", json={"code": "welcome10"}
        ),
        200,
    )

    assert order["promotion_code"] == "WELCOME10"
    assert order["discount"] == 25.0
    assert order["total"] == 224.99


@pytest.mark.parametrize(
    ("code", "message"),
    [("NOPE", "Unknown promotion code"), ("WINTER5", "has expired")],
)
def test_bad_promotions_are_rejected(api, code, message):
    order = new_order(api)

    response = api.post(f"/orders/{order['id']}/promotion", json={"code": code})

    assert response.status_code == 422
    assert message in response.json()["message"]


def test_empty_order_cannot_be_submitted(api):
    order = new_order(api, items=())

    response = api.post(f"/orders/{order['id']}/submit")

    assert response.status_code == 422
    assert response.json()["message"] == "Order has no items"


def test_items_cannot_change_after_submit(api):
    order = new_order(api)
    step(api, order["id"], "submit", 200)

    response = api.post(
        f"/orders/{order['id']}/items",
        json={"product_id": "prd_2", "quantity": 1},
    )

    assert response.status_code == 409
    assert response.json()["expected"] == ["DRAFT"]


def test_out_of_order_step_is_409_with_current_and_expected(api):
    order = new_order(api)

    response = api.post(f"/orders/{order['id']}/payment/authorize")

    assert response.status_code == 409
    body = response.json()
    assert body["status"] == "DRAFT"
    assert body["expected"] == ["RISK_APPROVED"]
    assert body["message"].startswith("Cannot run authorize_payment")


def test_unknown_order_is_404(api):
    assert api.get("/orders/ord_404").status_code == 404
