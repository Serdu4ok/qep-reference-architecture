"""
Live end-to-end test: one call to the running QEP Service drives a fresh
order through all 16 steps on the running demo backend.

This is the "one click instead of an afternoon in Postman" path: the
test only talks to the `service` fixture's HTTP client, never imports
MainFlow or the flow classes.
"""

import pytest

pytestmark = pytest.mark.live


def test_one_call_drives_an_order_to_delivered(service):
    order = service.orders.run_lifecycle()

    assert order.status == "DELIVERED"
    assert order.tracking_number
    assert order.invoice_id
    assert order.payment_captured is True


def test_stop_returns_a_submitted_order_ready_for_manual_testing(service):
    order = service.orders.run_lifecycle(stop="SubmitOrder", item_count=3)

    assert order.status == "SUBMITTED"
    assert len(order.items) == 3


def test_a_stopped_order_can_be_resumed_to_delivered(service):
    submitted = service.orders.run_lifecycle(stop="SubmitOrder")

    delivered = service.orders.run_lifecycle(order_id=submitted.order_id)

    assert delivered.order_id == submitted.order_id
    assert delivered.status == "DELIVERED"
