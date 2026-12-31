"""Fixtures: an app with a fake clock, so no test ever really waits."""

import asyncio
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from demo_backend.app import create_app
from demo_backend.config import Settings

INSTANT = {"profile": "instant", "delay_scale": 0.0, "jitter": 0.0}
REALISTIC_NO_JITTER = {"profile": "realistic", "delay_scale": 1.0, "jitter": 0}


class FakeClock:
    """Injected as both `clock` and `sleep`: sleeping moves time on."""

    def __init__(self, start: float = 1_800_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds

    async def sleep(self, seconds: float) -> None:
        self.now += seconds
        # Yield like a real sleep so concurrent requests interleave.
        await asyncio.sleep(0)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_client(clock: FakeClock) -> Callable[..., TestClient]:
    """Build an unauthenticated client; kwargs override Settings."""

    def factory(**overrides) -> TestClient:
        settings = Settings(**{**INSTANT, **overrides})
        app = create_app(settings, clock=clock, sleep=clock.sleep, seed=7)
        return TestClient(app)

    return factory


def login(client: TestClient, **body) -> dict:
    payload = {"username": "qa_user", "password": "qa_password", **body}
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def authenticate(client: TestClient) -> TestClient:
    token = login(client)["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest.fixture
def api(make_client) -> TestClient:
    """Logged-in client on the instant profile."""
    return authenticate(make_client())
