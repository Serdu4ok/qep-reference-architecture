"""Start order-lifecycle runs as background jobs (poll /api/jobs/{id})."""

from fastapi import APIRouter, Request

from core.commands.pipeline import CommandPipeline, PipelineListener
from core.exceptions import PipelineConfigError
from core.models.job import BatchParams, Job
from core.models.order import OrderLifecycle, OrderLifecycleParams
from service.flow.order_flow import OrderLifecycleFlow
from service.jobs.job_manager import JobManager
from src.main_flow import MainFlow

FLOW_NAME = "order_lifecycle"

router = APIRouter()


def _validate(params: OrderLifecycleParams) -> None:
    """Reject impossible slices now (422) rather than in a failed job."""
    CommandPipeline.select(
        OrderLifecycleFlow().get_commands(None), params.start, params.stop
    )


def _submit(request: Request, params: OrderLifecycleParams) -> Job:
    jobs: JobManager = request.app.state.jobs

    async def runner(listener: PipelineListener) -> OrderLifecycle:
        # A fresh MainFlow per job: each run owns its token (ADR 0007).
        return await MainFlow().run_order_lifecycle(params, listener)

    return jobs.submit(FLOW_NAME, params, runner)


@router.post(
    "/api/orders/lifecycle/jobs",
    status_code=202,
    response_model=Job,
    summary="Start one order-lifecycle run (all 16 steps, a slice, or a "
    "resume)",
)
async def start_order_lifecycle(
    params: OrderLifecycleParams, request: Request
) -> Job:
    _validate(params)
    return _submit(request, params)


@router.post(
    "/api/orders/lifecycle/jobs/batch",
    status_code=202,
    response_model=list[Job],
    summary="Start N independent order-lifecycle runs at once",
)
async def start_order_lifecycle_batch(
    batch: BatchParams, request: Request
) -> list[Job]:
    if batch.params.order_id is not None and batch.count > 1:
        raise PipelineConfigError(
            "A batch can't resume one order_id more than once; "
            "use count=1 or drop order_id"
        )
    _validate(batch.params)
    return [_submit(request, batch.params) for _ in range(batch.count)]
