"""JobManager: background runs, progress, failures, limits, expiry."""

import asyncio

import pytest

from core.exceptions import FlowStepError, StepExecutionError
from core.models.base_entity import BaseEntity
from core.models.job import JobStatus
from service.jobs.job_manager import JobManager


class Params(BaseEntity):
    n: int = 0


class Result(BaseEntity):
    order_id: str = "ord_1"
    status: str = "DELIVERED"


async def finished(manager: JobManager, job_id: str):
    for _ in range(500):
        job = manager.get(job_id)
        if job.status.finished:
            return job
        await asyncio.sleep(0.005)
    raise AssertionError(f"{job_id} never finished")


async def test_successful_job_records_result_and_steps():
    manager = JobManager()

    async def runner(listener):
        listener.step_skipped("Login", "already done")
        for step in ("A", "B"):
            listener.step_started(step)
            listener.step_finished(step, 0.01)
        return Result()

    job = manager.submit("demo", Params(n=1), runner)
    assert job.status in (JobStatus.QUEUED, JobStatus.RUNNING)
    done = await finished(manager, job.id)

    assert done.status is JobStatus.SUCCEEDED
    assert done.params == {"n": 1}
    assert done.result == {"order_id": "ord_1", "status": "DELIVERED"}
    assert done.completed_steps == ["A", "B"]
    assert done.skipped_steps == ["Login"]
    assert [s.outcome for s in done.steps] == [
        "skipped",
        "started",
        "finished",
        "started",
        "finished",
    ]
    assert done.current_step is None
    assert done.duration_seconds is not None


async def test_current_step_is_visible_while_running():
    manager = JobManager()
    release = asyncio.Event()

    async def runner(listener):
        listener.step_started("PackAndShip")
        await release.wait()
        listener.step_finished("PackAndShip", 1.0)
        return Result()

    job = manager.submit("demo", Params(), runner)
    await asyncio.sleep(0.01)

    assert manager.get(job.id).status is JobStatus.RUNNING
    assert manager.get(job.id).current_step == "PackAndShip"
    release.set()
    await finished(manager, job.id)


async def test_failed_step_keeps_partial_model_for_resume():
    manager = JobManager()

    async def runner(listener):
        listener.step_started("PackAndShip")
        cause = FlowStepError("PackAndShip", "carrier down")
        listener.step_failed("PackAndShip", cause, 0.5)
        raise StepExecutionError(
            "PackAndShip", Result(status="INVOICED"), cause
        )

    job = await finished(manager, manager.submit("d", Params(), runner).id)

    assert job.status is JobStatus.FAILED
    assert job.failed_step == "PackAndShip"
    assert job.error == "PackAndShip failed: carrier down"
    assert job.result == {"order_id": "ord_1", "status": "INVOICED"}


async def test_unexpected_error_fails_the_job_without_a_result():
    manager = JobManager()

    async def runner(listener):
        raise KeyError("boom")

    job = await finished(manager, manager.submit("d", Params(), runner).id)

    assert job.status is JobStatus.FAILED
    assert job.error == "KeyError: 'boom'"
    assert job.result is None


async def test_concurrency_limit_queues_extra_jobs():
    manager = JobManager(max_concurrent=2)
    running = 0
    peak = 0

    async def runner(listener):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.02)
        running -= 1
        return Result()

    jobs = [manager.submit("d", Params(), runner) for _ in range(5)]
    await asyncio.sleep(0.005)
    queued = len(manager.list_jobs(JobStatus.QUEUED))
    for job in jobs:
        await finished(manager, job.id)

    assert peak == 2
    assert queued == 3
    assert len(manager.list_jobs(JobStatus.SUCCEEDED)) == 5


async def test_finished_jobs_expire_after_ttl():
    now = [1000.0]
    manager = JobManager(ttl_seconds=60, clock=lambda: now[0])

    async def runner(listener):
        return Result()

    job = await finished(manager, manager.submit("d", Params(), runner).id)
    now[0] += 59
    still_there = manager.get(job.id)
    now[0] += 2

    assert still_there is not None
    assert manager.get(job.id) is None


async def test_shutdown_cancels_running_jobs():
    manager = JobManager()

    async def runner(listener):
        await asyncio.sleep(60)

    job = manager.submit("d", Params(), runner)
    await asyncio.sleep(0.01)
    await manager.shutdown()

    assert manager.get(job.id).status is JobStatus.FAILED
    assert "Cancelled" in manager.get(job.id).error


def test_max_concurrent_must_be_positive():
    with pytest.raises(ValueError):
        JobManager(max_concurrent=0)


def test_from_env(monkeypatch):
    monkeypatch.setenv("QEP_MAX_CONCURRENT_FLOWS", "7")
    monkeypatch.setenv("QEP_JOB_TTL_SECONDS", "30")

    manager = JobManager.from_env()

    assert (manager.max_concurrent, manager.ttl_seconds) == (7, 30.0)
