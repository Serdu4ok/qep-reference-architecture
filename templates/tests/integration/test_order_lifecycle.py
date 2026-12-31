"""The 16-step order lifecycle, end to end, against the demo backend."""

import asyncio

import pytest

from core.exceptions import (
    FlowStepError,
    ResponseException,
    StepExecutionError,
)
from core.models.order import OrderLifecycleParams
from tests.integration.conftest import flow_for, make_backend


async def test_full_lifecycle_reaches_delivered(make_flow):
    model = await make_flow().run_order_lifecycle(OrderLifecycleParams())

    assert model.status == "DELIVERED"
    for field in (
        "customer_id",
        "shipping_address_id",
        "billing_address_id",
        "payment_method_id",
        "order_id",
        "authorization_id",
        "invoice_id",
        "tracking_number",
    ):
        assert getattr(model, field), field
    assert model.payment_captured is True
    assert len(model.items) == 2


async def test_promotion_discounts_and_can_be_skipped(make_flow):
    with_code = await make_flow().run_order_lifecycle(
        OrderLifecycleParams(stop="ApplyPromotion")
    )
    without = await make_flow().run_order_lifecycle(
        OrderLifecycleParams(stop="ApplyPromotion", promotion_code=None)
    )

    subtotal = round(sum(i["line_total"] for i in with_code.items), 2)
    assert with_code.total == round(subtotal * 0.9, 2)
    assert without.total == round(
        sum(i["line_total"] for i in without.items), 2
    )


async def test_stop_leaves_the_order_at_that_step(make_flow):
    model = await make_flow().run_order_lifecycle(
        OrderLifecycleParams(stop="SubmitOrder", item_count=3)
    )

    assert model.status == "SUBMITTED"
    assert len(model.items) == 3
    assert model.invoice_id is None
    assert model.tracking_number is None


async def test_background_failure_names_the_step(make_flow):
    flow = make_flow(fail_step="shipment", fail_mode="always")

    with pytest.raises(StepExecutionError) as caught:
        await flow.run_order_lifecycle(OrderLifecycleParams())

    assert caught.value.step == "PackAndShip"
    assert isinstance(caught.value.cause, FlowStepError)
    assert str(caught.value) == (
        "PackAndShip failed: Injected failure in shipment (DEMO_FAIL_STEP)"
    )
    # The partial model says how far it got — enough to resume.
    assert caught.value.model.status == "INVOICED"


async def test_sync_failure_surfaces_the_backend_message(make_flow):
    flow = make_flow(fail_step="authorize_payment")

    with pytest.raises(StepExecutionError) as caught:
        await flow.run_order_lifecycle(OrderLifecycleParams())

    assert caught.value.step == "AuthorizePayment"
    assert isinstance(caught.value.cause, ResponseException)
    assert "503" in str(caught.value.cause)
    assert caught.value.model.status == "RISK_APPROVED"


async def test_out_of_order_step_is_a_negative_test_with_is_neg(make_flow):
    flow = make_flow()
    draft = await flow.run_order_lifecycle(
        OrderLifecycleParams(stop="AddItems")
    )

    error = await flow.api.payments.authorize_payment(
        draft.order_id, is_neg=True
    )

    assert error["status"] == "DRAFT"
    assert error["expected"] == ["RISK_APPROVED"]


async def test_many_lifecycles_run_concurrently_on_one_backend():
    """One MainFlow per run (each owns its token) on a shared backend."""
    backend = make_backend()
    flows = [flow_for(backend) for _ in range(5)]

    results = await asyncio.gather(
        *(f.run_order_lifecycle(OrderLifecycleParams()) for f in flows)
    )

    assert {r.status for r in results} == {"DELIVERED"}
    assert len({r.order_id for r in results}) == 5
    assert len({r.customer_id for r in results}) == 5
