from core.exceptions import FlowFailedError
from core.models.job import BatchParams, Job, JobStatus
from core.models.order import OrderLifecycle, OrderLifecycleParams
from service.sdk.service_client import ServiceClient
from service.sdk.service_requests.service_jobs import ServiceJobs

JOBS_PATH = "/api/orders/lifecycle/jobs"


def result_of(job: Job) -> OrderLifecycle:
    """A finished job's model, or FlowFailedError if it failed."""
    if job.status is JobStatus.FAILED:
        raise FlowFailedError(
            job.error or "Job failed",
            job.failed_step or "",
            job.result or {},
        )
    return OrderLifecycle(**job.result)


class ServiceOrders(ServiceClient):
    """
    One Service{Domain}(ServiceClient) class per domain — mirrors the
    route file it calls.

    Every run is a background job on the QEP Service. `start_*` return
    immediately; `run_*` start and wait, so they read like a function
    call even when the flow takes 15 minutes.
    """

    def __init__(self) -> None:
        super().__init__()
        self._jobs = ServiceJobs()

    @staticmethod
    def _params(params: OrderLifecycleParams | None, overrides: dict):
        return params or OrderLifecycleParams(**overrides)

    # ── start (non-blocking) ─────────────────────────────────────────

    def start_lifecycle(
        self, params: OrderLifecycleParams | None = None, **overrides
    ) -> Job:
        body = self._params(params, overrides).model_dump()
        return Job(**self.post(JOBS_PATH, body))

    def start_batch(
        self,
        count: int,
        params: OrderLifecycleParams | None = None,
        **overrides,
    ) -> list[Job]:
        batch = BatchParams(count=count, params=self._params(params, overrides))
        return [
            Job(**j)
            for j in self.post(f"{JOBS_PATH}/batch", batch.model_dump())
        ]

    # ── run (start + wait) ───────────────────────────────────────────

    def run_lifecycle(
        self, params: OrderLifecycleParams | None = None, **overrides
    ) -> OrderLifecycle:
        """
        Drive one order through the lifecycle and return the result.

            service.orders.run_lifecycle()                # all 16 steps
            service.orders.run_lifecycle(stop="SubmitOrder")
            service.orders.run_lifecycle(order_id="ord_7")  # resume

        A failed step raises FlowFailedError; its `.model["order_id"]`
        resumes the same order once the cause is fixed.
        """
        job = self.start_lifecycle(params, **overrides)
        return result_of(self._jobs.wait(job.id))

    def run_batch(
        self,
        count: int,
        params: OrderLifecycleParams | None = None,
        **overrides,
    ) -> list[Job]:
        """Start `count` runs at once and wait for all of them. Returns
        the finished jobs (some may have failed — check `.status`)."""
        jobs = self.start_batch(count, params, **overrides)
        return self._jobs.wait_all([j.id for j in jobs])
