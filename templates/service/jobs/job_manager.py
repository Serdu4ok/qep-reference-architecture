"""Run flows in the background and track them as jobs.

A 15-minute flow can't live inside one HTTP request. The route hands the
flow to JobManager and returns `202` with a job id immediately; the flow
runs as an asyncio task, reporting each step through a listener, and the
caller polls `GET /api/jobs/{id}`.

Jobs live in this process's memory: a restart loses running and
finished jobs. That's the right trade-off for a test tool you run next
to your suite — see ADR 0010 for when to move to Redis/a database or a
real task queue.
"""

import asyncio
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from core.commands.pipeline import PipelineListener
from core.exceptions import StepExecutionError
from core.models.base_entity import BaseEntity
from core.models.job import Job, JobStatus, StepRecord
from src.logger import get_logger

logger = get_logger("jobs")

DEFAULT_MAX_CONCURRENT = 20
DEFAULT_TTL_SECONDS = 3600.0

Runner = Callable[[PipelineListener], Awaitable[BaseEntity]]


def _dump(model) -> dict | None:
    dump = getattr(model, "model_dump", None)
    return dump(mode="json") if dump else None


class JobListener(PipelineListener):
    """Mirrors pipeline events onto the job record (and still logs)."""

    def __init__(self, job: Job, clock: Callable[[], datetime]) -> None:
        self._job = job
        self._now = clock

    def _record(self, step: str, outcome: str, seconds=None) -> None:
        self._job.steps.append(
            StepRecord(
                step=step, outcome=outcome, at=self._now(), seconds=seconds
            )
        )

    def step_started(self, step: str) -> None:
        super().step_started(step)
        self._job.current_step = step
        self._record(step, "started")

    def step_skipped(self, step: str, reason: str) -> None:
        super().step_skipped(step, reason)
        self._job.skipped_steps.append(step)
        self._record(step, "skipped")

    def step_finished(self, step: str, seconds: float) -> None:
        super().step_finished(step, seconds)
        self._job.completed_steps.append(step)
        self._job.current_step = None
        self._record(step, "finished", round(seconds, 3))

    def step_failed(self, step: str, error: BaseException, seconds: float):
        super().step_failed(step, error, seconds)
        self._record(step, "failed", round(seconds, 3))


class JobManager:
    """
    Starts flows as background tasks, at most `max_concurrent` at a
    time (the rest wait as QUEUED), and keeps finished jobs for
    `ttl_seconds`.
    """

    def __init__(
        self,
        max_concurrent: int = DEFAULT_MAX_CONCURRENT,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be >= 1")
        self.max_concurrent = max_concurrent
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._jobs: dict[str, Job] = {}
        self._tasks: set[asyncio.Task] = set()
        self._slots = asyncio.Semaphore(max_concurrent)

    @classmethod
    def from_env(cls) -> "JobManager":
        return cls(
            max_concurrent=int(
                os.environ.get(
                    "QEP_MAX_CONCURRENT_FLOWS", DEFAULT_MAX_CONCURRENT
                )
            ),
            ttl_seconds=float(
                os.environ.get("QEP_JOB_TTL_SECONDS", DEFAULT_TTL_SECONDS)
            ),
        )

    def _now(self) -> datetime:
        return datetime.fromtimestamp(self._clock(), tz=timezone.utc)

    # ── public API ───────────────────────────────────────────────────

    def submit(self, flow: str, params: BaseEntity, runner: Runner) -> Job:
        """Register a job and start it in the background. Must be
        called from inside the running event loop (e.g. a route)."""
        self._evict_expired()
        job = Job(
            id=f"job_{uuid.uuid4().hex[:12]}",
            flow=flow,
            params=params.model_dump(mode="json"),
            created_at=self._now(),
        )
        self._jobs[job.id] = job
        task = asyncio.create_task(self._run(job, runner), name=job.id)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    def get(self, job_id: str) -> Job | None:
        self._evict_expired()
        return self._jobs.get(job_id)

    def list_jobs(self, status: JobStatus | None = None) -> list[Job]:
        self._evict_expired()
        jobs = sorted(self._jobs.values(), key=lambda j: j.created_at)
        return [j for j in jobs if status is None or j.status == status]

    def running_count(self) -> int:
        return sum(j.status == JobStatus.RUNNING for j in self._jobs.values())

    async def shutdown(self) -> None:
        """Cancel unfinished jobs (on app shutdown)."""
        for task in list(self._tasks):
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    # ── internals ────────────────────────────────────────────────────

    async def _run(self, job: Job, runner: Runner) -> None:
        async with self._slots:
            job.status = JobStatus.RUNNING
            job.started_at = self._now()
            try:
                model = await runner(JobListener(job, self._now))
            except StepExecutionError as exc:
                job.failed_step = exc.step
                job.error = str(exc)
                job.result = _dump(exc.model)
                job.status = JobStatus.FAILED
            except asyncio.CancelledError:
                job.error = "Cancelled (QEP Service shutting down)"
                job.status = JobStatus.FAILED
                raise
            except Exception as exc:
                logger.exception("Job %s crashed", job.id)
                job.error = f"{type(exc).__name__}: {exc}"
                job.status = JobStatus.FAILED
            else:
                job.result = _dump(model)
                job.status = JobStatus.SUCCEEDED
            finally:
                job.current_step = None
                job.finished_at = self._now()
                logger.info(
                    "Job %s %s in %.1fs",
                    job.id,
                    job.status.value,
                    job.duration_seconds or 0.0,
                )

    def _evict_expired(self) -> None:
        cutoff = self._clock() - self.ttl_seconds
        expired = [
            job_id
            for job_id, job in self._jobs.items()
            if job.finished_at is not None
            and job.finished_at.timestamp() < cutoff
        ]
        for job_id in expired:
            del self._jobs[job_id]
