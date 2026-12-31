import os
import time
from collections.abc import Callable

from core.exceptions import PollTimeoutError
from core.models.job import Job, JobStatus
from service.sdk.service_client import ServiceClient

DEFAULT_POLL_SECONDS = 1.0
DEFAULT_WAIT_TIMEOUT_SECONDS = 1800.0


class ServiceJobs(ServiceClient):
    """Poll background jobs started by any Service{Domain} client."""

    def fetch(self, job_id: str) -> Job:
        return Job(**self.get(f"/api/jobs/{job_id}"))

    def list_jobs(self, status: JobStatus | None = None) -> list[Job]:
        query = f"?status={status.value}" if status else ""
        return [Job(**j) for j in self.get(f"/api/jobs{query}")]

    def wait(
        self,
        job_id: str,
        timeout: float | None = None,
        interval: float | None = None,
        on_update: Callable[[Job], None] | None = None,
    ) -> Job:
        """
        Poll until the job finishes and return it (succeeded or failed).

        Defaults: QEP_JOB_POLL_INTERVAL_SECONDS (1s) and
        QEP_JOB_WAIT_TIMEOUT_SECONDS (30 min). `on_update` is called on
        every poll — handy for printing `job.current_step`.
        """
        interval = interval or float(
            os.environ.get(
                "QEP_JOB_POLL_INTERVAL_SECONDS", DEFAULT_POLL_SECONDS
            )
        )
        timeout = timeout or float(
            os.environ.get(
                "QEP_JOB_WAIT_TIMEOUT_SECONDS", DEFAULT_WAIT_TIMEOUT_SECONDS
            )
        )
        deadline = time.monotonic() + timeout
        while True:
            job = self.fetch(job_id)
            if on_update is not None:
                on_update(job)
            if job.status.finished:
                return job
            if time.monotonic() >= deadline:
                raise PollTimeoutError(
                    f"Job {job_id} still {job.status.value} "
                    f"(at {job.current_step}) after {timeout:g}s"
                )
            time.sleep(interval)

    def wait_all(self, job_ids: list[str], **kwargs) -> list[Job]:
        """Wait for every job; order matches `job_ids`."""
        return [self.wait(job_id, **kwargs) for job_id in job_ids]
