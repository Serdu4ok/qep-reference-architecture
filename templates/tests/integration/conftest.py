"""
Run the real QEP flow against the demo backend *in-process*.

ApiSupport accepts an httpx transport, so we hand it an ASGITransport
wrapping the demo backend app: every request goes through the real
routes, state machine and validation, with no server and no network.

If you copied `templates/` without `../demo_backend`, these tests skip.
"""

import sys
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from api_client.api_support import ApiSupport
from core.cache.auth_cache import AuthCache, StaticCache
from src.main_flow import MainFlow

REPO_ROOT = Path(__file__).resolve().parents[3]
if (REPO_ROOT / "demo_backend").is_dir() and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

demo_app = pytest.importorskip("demo_backend.app")
demo_config = pytest.importorskip("demo_backend.config")


@pytest.fixture(autouse=True)
def fresh_caches():
    # Caches are process-wide singletons; each test gets its own
    # backend, so start every test with nothing cached.
    for cache in (AuthCache(), StaticCache()):
        cache.clear()
    yield
    for cache in (AuthCache(), StaticCache()):
        cache.clear()


@pytest.fixture(autouse=True)
def poll_without_waiting(monkeypatch):
    # The instant profile finishes background steps by the next read.
    monkeypatch.setenv("QEP_POLL_INTERVAL_SECONDS", "0")
    monkeypatch.setenv("QEP_POLL_TIMEOUT_SECONDS", "5")


def make_backend(**settings) -> httpx.ASGITransport:
    """A fresh in-memory demo backend; kwargs → demo Settings."""
    backend = demo_app.create_app(
        demo_config.Settings(
            profile="instant", delay_scale=0.0, jitter=0.0, **settings
        ),
        seed=1,
    )
    return httpx.ASGITransport(app=backend)


def flow_for(backend: httpx.ASGITransport) -> MainFlow:
    """A MainFlow with its own ApiSupport (and token) on `backend`."""
    return MainFlow(ApiSupport(api_url="http://demo", transport=backend))


@pytest.fixture
def make_flow() -> Callable[..., MainFlow]:
    """MainFlow wired to a fresh demo backend; kwargs → demo Settings."""

    def factory(**settings) -> MainFlow:
        return flow_for(make_backend(**settings))

    return factory
