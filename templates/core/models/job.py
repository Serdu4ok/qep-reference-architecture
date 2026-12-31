"""A long-running flow, tracked as a job: start it, then poll it."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Dict, List, Optional

from pydantic import Field

from core.models.base_entity import BaseEntity
from core.models.order import OrderLifecycleParams


class JobStatus(StrEnum):
    QUEUED = "queued"  # accepted, waiting for a concurrency slot
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"

    @property
    def finished(self) -> bool:
        return self in (JobStatus.SUCCEEDED, JobStatus.FAILED)


class StepRecord(BaseEntity):
    """One pipeline event, as the job saw it."""

    step: str
    outcome: str  # started | skipped | finished | failed
    at: datetime
    seconds: Optional[float] = None


class Job(BaseEntity):
    """
    Everything a caller needs while a flow runs and after it ends:
    where it is now (`current_step`), what happened (`steps`), and the
    result — the full model on success, the partial model on failure
    (its `order_id` is what resumes it).
    """

    id: str
    flow: str
    status: JobStatus = JobStatus.QUEUED
    params: Dict[str, Any] = Field(default_factory=dict)
    current_step: Optional[str] = None
    completed_steps: List[str] = Field(default_factory=list)
    skipped_steps: List[str] = Field(default_factory=list)
    steps: List[StepRecord] = Field(default_factory=list)
    failed_step: Optional[str] = None
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.started_at is None or self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()


class BatchParams(BaseEntity):
    """Start `count` independent runs of the same flow at once."""

    count: int = Field(ge=1, le=100)
    params: OrderLifecycleParams = Field(default_factory=OrderLifecycleParams)
