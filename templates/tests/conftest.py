"""
Root conftest — exposes the core QEP fixtures to the whole test suite.

Add your domain-specific fixtures here or in a separate
tests/fixtures/ module and import them below.
"""

from src.env import load_env

# Same resolution as the QEP Service (shell > .env.{ENV} > .env.example), so
# the `api` fixture talks to the same backend the QEP Service does.
load_env()

from tests.fixtures.api_fixtures import api, service  # noqa: E402, F401
