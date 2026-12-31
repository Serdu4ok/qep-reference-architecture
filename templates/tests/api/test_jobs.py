"""
Live: the claim the whole architecture exists for, measured.

One order takes as long as its slowest dependencies allow — QEP can't
make the backend faster. What it changes is that N orders take about
as long as one, because each run is an independent background job.
"""

import time

import pytest

from core.models.job import JobStatus

pytestmark = pytest.mark.live

BATCH = 5


def test_a_batch_takes_about_as_long_as_one_order(service):
    started = time.monotonic()
    service.orders.run_lifecycle()
    single = time.monotonic() - started

    started = time.monotonic()
    jobs = service.orders.run_batch(BATCH)
    batch = time.monotonic() - started

    assert {j.status for j in jobs} == {JobStatus.SUCCEEDED}
    assert len({j.result["order_id"] for j in jobs}) == BATCH
    print(
        f"\n1 order: {single:.1f}s | {BATCH} orders concurrently: "
        f"{batch:.1f}s | {BATCH} orders one by one would be "
        f"~{single * BATCH:.0f}s"
    )
    assert batch < single * 2, (single, batch)


def test_job_reports_progress_while_it_runs(service):
    job = service.orders.start_lifecycle()
    seen: set[str] = set()

    done = service.jobs.wait(
        job.id,
        interval=0.1,
        on_update=lambda j: j.current_step and seen.add(j.current_step),
    )

    assert done.status is JobStatus.SUCCEEDED
    assert len(done.completed_steps) == 16
    # Polling every 0.1s on a ~10s flow sees several steps in flight.
    assert len(seen) >= 3, seen
