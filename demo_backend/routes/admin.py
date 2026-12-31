"""Health and demo controls. Nothing here belongs in a real system."""

from fastapi import APIRouter, Depends, Request

from demo_backend.deps import current_user, get_settings, get_store

router = APIRouter(tags=["Admin"])


@router.get("/health")
async def health(request: Request) -> dict:
    settings = get_settings(request)
    return {"status": "ok", "profile": settings.profile}


@router.get("/admin/config", dependencies=[Depends(current_user)])
async def config(request: Request) -> dict:
    return get_settings(request).public_view()


@router.post(
    "/admin/reset", status_code=204, dependencies=[Depends(current_user)]
)
async def reset(request: Request) -> None:
    """Wipe all customers, orders, and tokens (the caller included)."""
    get_store(request).reset()
