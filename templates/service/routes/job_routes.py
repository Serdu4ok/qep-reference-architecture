from fastapi import APIRouter, HTTPException, Request

from core.models.job import Job, JobStatus
from service.jobs.job_manager import JobManager

router = APIRouter(prefix="/api/jobs")


def _jobs(request: Request) -> JobManager:
    return request.app.state.jobs


@router.get("", response_model=list[Job], summary="List jobs")
async def list_jobs(request: Request, status: JobStatus | None = None):
    return _jobs(request).list_jobs(status)


@router.get("/{job_id}", response_model=Job, summary="Poll one job")
async def get_job(job_id: str, request: Request) -> Job:
    job = _jobs(request).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return job
