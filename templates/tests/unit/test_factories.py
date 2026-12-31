"""Factories generate data; overrides always win (principle 9)."""

import pytest

from core.factories.base_factory import BaseFactory
from core.factories.customer_factory import AddressFactory, CustomerFactory
from core.factories.order_factory import (
    OrderItemFactory,
    OrderLifecycleFactory,
)
from core.models.order import OrderLifecycleParams


def test_customer_emails_are_unique_and_undeliverable():
    emails = [c.email for c in CustomerFactory().create_batch(200)]

    assert len(set(emails)) == 200
    assert all(e.endswith("@example.test") for e in emails)


def test_customer_overrides_win():
    customer = CustomerFactory().create(email="fixed@example.test")

    assert customer.email == "fixed@example.test"


@pytest.mark.parametrize("kind", ["shipping", "billing"])
def test_address_type_and_valid_country(kind):
    address = AddressFactory().create(type=kind)

    assert address.type == kind
    assert len(address.country) == 2 and address.country.isupper()


def test_order_item_quantity_range_and_override():
    items = OrderItemFactory().create_batch(50, product_id="prd_7")

    assert {i.product_id for i in items} == {"prd_7"}
    assert all(1 <= i.quantity <= 3 for i in items)


def test_lifecycle_factory_generates_every_input(monkeypatch):
    monkeypatch.setenv("QEP_API_USERNAME", "qa_user")
    monkeypatch.setenv("QEP_API_PASSWORD", "secret")
    params = OrderLifecycleParams(
        item_count=3, promotion_code=None, payment_method_type="wallet"
    )

    model = OrderLifecycleFactory().create(params)

    assert (model.username, model.password) == ("qa_user", "secret")
    assert model.shipping_address.type == "shipping"
    assert model.billing_address.type == "billing"
    assert (model.item_count, model.promotion_code) == (3, None)
    assert model.payment_method_type == "wallet"
    assert model.order_id is None and model.status is None


def test_lifecycle_model_never_serializes_credentials(monkeypatch):
    monkeypatch.setenv("QEP_API_PASSWORD", "secret")

    dumped = OrderLifecycleFactory().create().model_dump()

    assert "password" not in dumped
    assert "username" not in dumped


def test_base_factory_requires_create():
    with pytest.raises(NotImplementedError):
        BaseFactory().create()
