"""Resuming an existing order from wherever it is (ADR 0009)."""

import asyncio

import pytest

from core.commands.pipeline import PipelineListener
from core.exceptions import (
    PipelineConfigError,
    StepExecutionError,
    StepPreconditionError,
)
from core.models.order import OrderLifecycleParams
from tests.integration.conftest import flow_for, make_backend


class Recorder(PipelineListener):
    def __init__(self) -> None:
        self.ran: list[str] = []
        self.skipped: list[str] = []

    def step_started(self, step):
        self.ran.append(step)

    def step_skipped(self, step, reason):
        self.skipped.append(step)


def store_of(backend):
    return backend.app.state.store


async def test_resume_continues_the_same_order_without_redoing_steps():
    backend = make_backend()
    submitted = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(stop="SubmitOrder")
    )
    customers_before = len(store_of(backend).customers)
    recorder = Recorder()

    resumed = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=submitted.order_id), listener=recorder
    )

    assert resumed.status == "DELIVERED"
    assert resumed.order_id == submitted.order_id
    assert resumed.customer_id == submitted.customer_id
    assert len(store_of(backend).customers) == customers_before
    assert recorder.ran == [
        "RiskCheck",
        "AuthorizePayment",
        "ReserveInventory",
        "GenerateInvoice",
        "PackAndShip",
        "ConfirmDelivery",
    ]
    assert "CreateCustomer" in recorder.skipped
    assert "SubmitOrder" in recorder.skipped


async def test_resume_restores_customer_details_from_the_backend():
    backend = make_backend()
    draft = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(stop="CreateOrder", payment_method_type="wallet")
    )

    resumed = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=draft.order_id, stop="CreateOrder")
    )

    assert resumed.customer.email == draft.customer.email
    assert resumed.shipping_address == draft.shipping_address
    assert resumed.payment_method_type == "wallet"


async def test_resume_with_stop_advances_only_so_far():
    backend = make_backend()
    draft = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(stop="AddItems")
    )

    paid = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=draft.order_id, stop="AuthorizePayment")
    )

    assert paid.status == "PAYMENT_AUTHORIZED"
    assert paid.applied_promotion_code == "WELCOME10"


async def test_resume_after_a_sync_failure_finishes_the_order():
    """The demo backend fails authorize_payment once per order."""
    backend = make_backend(fail_step="authorize_payment")

    with pytest.raises(StepExecutionError) as caught:
        await flow_for(backend).run_order_lifecycle(OrderLifecycleParams())
    order_id = caught.value.model.order_id

    resumed = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=order_id)
    )

    assert resumed.status == "DELIVERED"
    assert resumed.order_id == order_id


async def test_resume_after_a_background_failure_finishes_the_order():
    backend = make_backend(fail_step="shipment")

    with pytest.raises(StepExecutionError) as caught:
        await flow_for(backend).run_order_lifecycle(OrderLifecycleParams())

    resumed = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=caught.value.model.order_id)
    )

    assert caught.value.step == "PackAndShip"
    assert resumed.status == "DELIVERED"
    assert resumed.tracking_number


async def test_resume_waits_out_a_background_step_already_running(
    monkeypatch,
):
    """Order is RISK_REVIEW: resuming must wait, not start it again."""
    monkeypatch.setenv("QEP_POLL_INTERVAL_SECONDS", "0.01")
    backend = make_backend()
    store = store_of(backend)
    flow = flow_for(backend)
    submitted = await flow.run_order_lifecycle(
        OrderLifecycleParams(stop="SubmitOrder")
    )
    await flow.api.payments.start_risk_check(submitted.order_id)
    # Push the background step's finish 0.2s into the future.
    plan = store.plans[submitted.order_id]
    plan.due[-1] = (store.clock() + 0.2, plan.due[-1][1])

    resumed = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=submitted.order_id, stop="RiskCheck")
    )

    assert resumed.status == "RISK_APPROVED"
    statuses = [h.status.value for h in store.orders[resumed.order_id].history]
    assert statuses.count("RISK_REVIEW") == 1  # started exactly once


async def test_resuming_a_finished_order_changes_nothing():
    backend = make_backend()
    done = await flow_for(backend).run_order_lifecycle(OrderLifecycleParams())
    recorder = Recorder()

    again = await flow_for(backend).run_order_lifecycle(
        OrderLifecycleParams(order_id=done.order_id), listener=recorder
    )

    assert again.status == "DELIVERED"
    assert recorder.ran == []


async def test_unknown_order_id_is_a_clear_error():
    with pytest.raises(PipelineConfigError, match="ord_999.*not found"):
        await flow_for(make_backend()).run_order_lifecycle(
            OrderLifecycleParams(order_id="ord_999")
        )


async def test_explicit_start_without_state_names_what_is_missing():
    with pytest.raises(StepPreconditionError) as caught:
        await flow_for(make_backend()).run_order_lifecycle(
            OrderLifecycleParams(start="SubmitOrder")
        )

    assert caught.value.step == "SubmitOrder"
    assert caught.value.missing == ["order_id", "items"]


async def test_many_resumes_run_concurrently():
    backend = make_backend()
    drafts = await asyncio.gather(
        *(
            flow_for(backend).run_order_lifecycle(
                OrderLifecycleParams(stop="SubmitOrder")
            )
            for _ in range(5)
        )
    )

    done = await asyncio.gather(
        *(
            flow_for(backend).run_order_lifecycle(
                OrderLifecycleParams(order_id=d.order_id)
            )
            for d in drafts
        )
    )

    assert {d.status for d in done} == {"DELIVERED"}
    assert {d.order_id for d in done} == {d.order_id for d in drafts}
