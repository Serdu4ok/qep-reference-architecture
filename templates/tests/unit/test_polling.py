"""poll_until and wait_for_order — the "QEP waits for you" logic."""

import pytest

from core.commands.polling import poll_until
from core.exceptions import FlowStepError, PollTimeoutError
from service.flow.steps.common import wait_for_order


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def sequence(*values):
    remaining = list(values)

    async def fetch():
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    return fetch


async def test_returns_first_result_that_is_done():
    t = FakeTime()

    result = await poll_until(
        sequence(1, 2, 3),
        lambda v: v >= 3,
        description="x",
        interval=2,
        timeout=60,
        sleep=t.sleep,
        clock=t.clock,
    )

    assert result == 3
    assert t.sleeps == [2, 2]


async def test_times_out_with_description():
    t = FakeTime()

    with pytest.raises(PollTimeoutError, match="waiting for the thing"):
        await poll_until(
            sequence(0),
            lambda v: False,
            description="the thing",
            interval=5,
            timeout=12,
            sleep=t.sleep,
            clock=t.clock,
        )

    assert t.now >= 12


async def test_interval_and_timeout_default_from_env(monkeypatch):
    monkeypatch.setenv("QEP_POLL_INTERVAL_SECONDS", "0.25")
    monkeypatch.setenv("QEP_POLL_TIMEOUT_SECONDS", "1")
    t = FakeTime()

    with pytest.raises(PollTimeoutError, match="after 1s"):
        await poll_until(
            sequence(0),
            lambda v: False,
            description="x",
            sleep=t.sleep,
            clock=t.clock,
        )

    assert set(t.sleeps) == {0.25}


class FakeOrders:
    """Stands in for MainApi.orders, returning a scripted sequence."""

    def __init__(self, *orders: dict) -> None:
        self._fetch = sequence(*orders)

    async def get_order(self, order_id: str) -> dict:
        return await self._fetch()


class FakeClient:
    def __init__(self, *orders: dict) -> None:
        self.orders = FakeOrders(*orders)


def order(status, pending=None, last_error=None) -> dict:
    return {"status": status, "pending": pending, "last_error": last_error}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setenv("QEP_POLL_INTERVAL_SECONDS", "0")


async def test_wait_for_order_waits_while_pending():
    client = FakeClient(
        order("RISK_REVIEW", pending={"step": "risk_check"}),
        order("RISK_REVIEW", pending={"step": "risk_check"}),
        order("RISK_APPROVED"),
    )

    result = await wait_for_order(client, "ord_1", "RISK_APPROVED", "Risk")

    assert result["status"] == "RISK_APPROVED"


async def test_wait_for_order_fails_fast_on_backend_error():
    client = FakeClient(
        order("RISK_REVIEW", pending={"step": "risk_check"}),
        order("SUBMITTED", last_error={"message": "Injected failure"}),
    )

    with pytest.raises(FlowStepError) as caught:
        await wait_for_order(client, "ord_1", "RISK_APPROVED", "RiskCheck")

    assert caught.value.step == "RiskCheck"
    assert "Injected failure" in str(caught.value)
