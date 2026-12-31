from fastapi import APIRouter

from core.cache.auth_cache import AuthCache

router = APIRouter(prefix="/cache")


@router.delete("", summary="Clear the auth cache")
def clear_cache(role: str | None = None) -> dict:
    AuthCache().clear(role)
    return {"cleared": True, "role": role or "all"}


@router.get("/status", summary="Auth cache status")
def cache_status() -> dict:
    return AuthCache().status()
