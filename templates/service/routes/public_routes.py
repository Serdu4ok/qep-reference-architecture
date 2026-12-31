import os

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    message: str
    env: str


@router.get("/health_check", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        message="Up and running",
        env=os.environ.get("ENV", "dev"),
    )
