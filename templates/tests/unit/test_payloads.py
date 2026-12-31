"""Payload builders are pure functions — assert on their shape only.

Each area has one Payload class with one method per endpoint.
"""

import pytest

from api_client.payloads.auth_payload import AuthPayload
from api_client.payloads.catalog_payload import CatalogPayload
from api_client.payloads.customer_payload import CustomerPayload
from api_client.payloads.fulfilment_payload import FulfilmentPayload
from api_client.payloads.order_payload import OrderPayload
from api_client.payloads.payment_payload import PaymentPayload


def test_login_omits_optional_expiry_when_not_given():
    payload = AuthPayload.login("user", "pass")

    assert (payload.method, payload.path) == ("POST", "/auth/login")
    assert payload.json == {"username": "user", "password": "pass"}


def test_login_includes_expiry_when_given():
    assert AuthPayload.login("u", "p", 5).json["expires_in_mins"] == 5


def test_customer_omits_phone_when_not_given():
    payload = CustomerPayload.create_customer("Ada", "Byte", "a@x.test")

    assert "phone" not in payload.json


def test_address_maps_type_field():
    payload = CustomerPayload.add_address(
        "cus_1", "billing", "1 St", "Town", "12345", "US"
    )

    assert payload.path == "/customers/cus_1/addresses"
    assert payload.json["type"] == "billing"


def test_order_payload_carries_all_references():
    payload = OrderPayload.create_order("cus_1", "adr_1", "adr_2", "pm_1")

    assert payload.json == {
        "customer_id": "cus_1",
        "shipping_address_id": "adr_1",
        "billing_address_id": "adr_2",
        "payment_method_id": "pm_1",
    }


@pytest.mark.parametrize(
    ("payload", "method", "path"),
    [
        (AuthPayload.refresh("r"), "POST", "/auth/refresh"),
        (AuthPayload.logout(), "POST", "/auth/logout"),
        (AuthPayload.me(), "GET", "/auth/me"),
        (CustomerPayload.get_customer("c"), "GET", "/customers/c"),
        (
            CustomerPayload.add_payment_method("c", "wallet", "W"),
            "POST",
            "/customers/c/payment-methods",
        ),
        (CatalogPayload.list_products(), "GET", "/catalog/products"),
        (CatalogPayload.get_product("p"), "GET", "/catalog/products/p"),
        (OrderPayload.get_order("o"), "GET", "/orders/o"),
        (OrderPayload.add_item("o", "p", 2), "POST", "/orders/o/items"),
        (
            OrderPayload.apply_promotion("o", "X"),
            "POST",
            "/orders/o/promotion",
        ),
        (OrderPayload.submit_order("o"), "POST", "/orders/o/submit"),
        (PaymentPayload.start_risk_check("o"), "POST", "/orders/o/risk-check"),
        (
            PaymentPayload.authorize_payment("o"),
            "POST",
            "/orders/o/payment/authorize",
        ),
        (PaymentPayload.start_invoice("o"), "POST", "/orders/o/invoice"),
        (
            FulfilmentPayload.reserve_inventory("o"),
            "POST",
            "/orders/o/inventory/reservation",
        ),
        (FulfilmentPayload.start_shipment("o"), "POST", "/orders/o/shipment"),
        (FulfilmentPayload.start_delivery("o"), "POST", "/orders/o/delivery"),
    ],
)
def test_every_payload_targets_the_right_endpoint(payload, method, path):
    assert (payload.method, payload.path) == (method, path)
