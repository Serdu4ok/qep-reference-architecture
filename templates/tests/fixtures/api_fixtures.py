"""
Core pytest fixtures for QEP-based test suites.

Import these in your conftest.py:

    from tests.fixtures.api_fixtures import api, service
"""

from typing import Generator

import pytest

from service.sdk.service_api import ServiceApi
from src.main_api import MainApi


@pytest.fixture(scope="function")
def api() -> Generator[MainApi, None, None]:
    """
    Function-scoped MainApi instance.

    A fresh instance per test ensures no cross-test token or
    session state leakage. Token is cleared on teardown.
    """
    main_api = MainApi()
    yield main_api
    main_api.clear_session()


@pytest.fixture(scope="session")
def service() -> Generator[ServiceApi, None, None]:
    """
    Session-scoped HTTP client for the QEP Service.

    Shared across all tests in the session — the QEP Service
    itself is stateless between requests.
    """
    yield ServiceApi()
