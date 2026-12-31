"""Jobs running the real flow, and the caches doing real work."""

import asyncio

from api_client.api_requests.catalog_api import CatalogAPI
from core.models.job import JobStatus
from core.models.order import OrderLifecycleParams
from service.jobs.job_manager import JobManager
from tests.integration.conftest import flow_for, make_backend


def logins(backend) -> int:
    """Access tokens the demo backend has issued (one per login)."""
    return len(backend.app.state.store._access_tokens)


async def test_one_login_serves_many_sequential_runs():
    backend = make_backend()

    for _ in range(3):
        await flow_for(backend).run_order_lifecycle(
            OrderLifecycleParams(stop="CreateCustomer")
        )

    assert logins(backend) == 1


async def test_concurrent_runs_share_a_single_login():
    backend = make_backend()

    await asyncio.gather(
        *(
            flow_for(backend).run_order_lifecycle(
                OrderLifecycleParams(stop="CreateCustomer")
            )
            for _ in range(10)
        )
    )

    assert logins(backend) == 1


async def test_cached_token_rejected_by_backend_triggers_a_new_login():
    """A restarted backend forgets tokens; QEP must recover on its own."""
    first = make_backend()
    await flow_for(first).run_order_lifecycle(
        OrderLifecycleParams(stop="Login")
    )
    restarted = make_backend()

    model = await flow_for(restarted).run_order_lifecycle(
        OrderLifecycleParams(stop="CreateCustomer")
    )

    assert model.customer_id
    assert logins(restarted) == 1


async def test_catalog_is_fetched_once_across_runs(monkeypatch):
    calls = 0
    original = CatalogAPI.list_products

    async def counting(self, is_neg=False):
        nonlocal calls
        calls += 1
        return await original(self, is_neg)

    monkeypatch.setattr(CatalogAPI, "list_products", counting)
    backend = make_backend()

    for _ in range(3):
        await flow_for(backend).run_order_lifecycle(
            OrderLifecycleParams(stop="LoadCatalog")
        )

    assert calls == 1


async def finished(manager: JobManager, job_id: str):
    for _ in range(1000):
        job = manager.get(job_id)
        if job.status.finished:
            return job
        await asyncio.sleep(0.005)
    raise AssertionError("job never finished")


async def test_job_runs_the_real_flow_and_records_every_step():
    backend = make_backend()
    manager = JobManager()
    params = OrderLifecycleParams()

    async def runner(listener):
        return await flow_for(backend).run_order_lifecycle(params, listener)

    job = await finished(manager, manager.submit("order", params, runner).id)

    assert job.status is JobStatus.SUCCEEDED
    assert len(job.completed_steps) == 16
    assert job.completed_steps[-1] == "ConfirmDelivery"
    assert job.result["status"] == "DELIVERED"


async def test_failed_job_then_resume_job_finishes_the_same_order():
    backend = make_backend(fail_step="generate_invoice")
    manager = JobManager()

    def runner_for(params):
        async def runner(listener):
            return await flow_for(backend).run_order_lifecycle(params, listener)

        return runner

    first = OrderLifecycleParams()
    failed = await finished(
        manager, manager.submit("order", first, runner_for(first)).id
    )
    resume = OrderLifecycleParams(order_id=failed.result["order_id"])
    resumed = await finished(
        manager, manager.submit("order", resume, runner_for(resume)).id
    )

    assert failed.status is JobStatus.FAILED
    assert failed.failed_step == "GenerateInvoice"
    assert resumed.status is JobStatus.SUCCEEDED
    assert resumed.result["order_id"] == failed.result["order_id"]
    assert "GenerateInvoice" in resumed.completed_steps
    assert "RiskCheck" in resumed.skipped_steps
