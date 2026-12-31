"""
Live negative test of the `is_neg` contract (ADR 0003) against the demo
backend, through the `api` fixture — no QEP Service needed.
"""

import pytest

pytestmark = pytest.mark.live


async def test_wrong_password_returns_error_body_instead_of_raising(api):
    error = await api.auth.login("qa_user", "wrong-password", is_neg=True)

    assert error == {"message": "Invalid credentials"}
