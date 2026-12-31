from fastapi import APIRouter, Depends, Request, Response

from demo_backend.deps import (
    current_user,
    get_settings,
    get_store,
    simulate_latency,
)
from demo_backend.errors import DemoError
from demo_backend.models import LoginRequest, RefreshRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request) -> TokenResponse:
    settings = get_settings(request)
    await simulate_latency(request, "login")
    if (body.username, body.password) != (
        settings.username,
        settings.password,
    ):
        raise DemoError(401, "Invalid credentials")
    minutes = body.expires_in_mins or settings.token_ttl_minutes
    return get_store(request).issue_tokens(body.username, minutes * 60)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, request: Request) -> TokenResponse:
    return get_store(request).refresh(body.refresh_token)


@router.post("/logout", status_code=204, dependencies=[Depends(current_user)])
async def logout(request: Request) -> Response:
    token = request.headers["Authorization"].partition(" ")[2]
    get_store(request).revoke(token)
    return Response(status_code=204)


@router.get("/me")
async def me(username: str = Depends(current_user)) -> dict:
    return {"username": username}
