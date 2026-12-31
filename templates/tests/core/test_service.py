"""QEP Service app + SDK, offline (no backend, no running server)."""

import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from requests import Response

import app as service_app
from core.exceptions import (
    FlowFailedError,
    FlowStepError,
    ResponseException,
    StepExecutionError,
)
from core.factories.order_factory import OrderLifecycleFactory
from core.models.job import Job, JobStatus
from service.jobs.job_manager import JobManager
from service.sdk.service_client import ServiceClient
from service.sdk.service_requests.service_orders import result_of
from src.main_flow import MainFlow

JOBS = "/api/orders/lifecycle/jobs"


@pytest.fixture
def client() -> Iterator[TestClient]:
    # The context manager runs the app's lifespan (creating the
    # JobManager) and keeps its event loop alive between requests, so
    # background jobs actually run. raise_server_exceptions=False lets
    # the global error handler respond.
    with TestClient(service_app.app, raise_server_exceptions=False) as c:
        yield c


def wait_for(client: TestClient, job_id: str) -> dict:
    for _ in range(200):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("succeeded", "failed"):
            return job
        time.sleep(0.01)
    raise AssertionError("job never finished")


def fake_success(captured: dict):
    async def run(self, params, listener=None):
        captured["params"] = params
        listener.step_started("Login")
        listener.step_finished("Login", 0.01)
        return OrderLifecycleFactory().create(
            params, username="u", password="secret", status="DELIVERED"
        )

    return run


def test_health_check(client):
    response = client.get("/health_check")

    assert response.status_code == 200
    assert response.json()["message"] == "Up and running"


def test_start_returns_202_then_job_succeeds(client, monkeypatch):
    captured = {}
    monkeypatch.setattr(MainFlow, "run_order_lifecycle", fake_success(captured))

    response = client.post(JOBS, json={"stop": "SubmitOrder", "item_count": 3})
    job = wait_for(client, response.json()["id"])

    assert response.status_code == 202
    assert response.json()["status"] in ("queued", "running")
    assert job["status"] == "succeeded"
    assert job["completed_steps"] == ["Login"]
    assert job["result"]["status"] == "DELIVERED"
    assert "password" not in job["result"]
    assert captured["params"].stop == "SubmitOrder"
    assert captured["params"].item_count == 3


def test_failed_step_is_recorded_on_the_job(client, monkeypatch):
    async def fail(self, params, listener=None):
        model = OrderLifecycleFactory().create(
            password="secret", order_id="ord_7", status="INVOICED"
        )
        cause = FlowStepError("PackAndShip", "carrier down")
        raise StepExecutionError("PackAndShip", model, cause)

    monkeypatch.setattr(MainFlow, "run_order_lifecycle", fail)

    job = wait_for(client, client.post(JOBS, json={}).json()["id"])

    assert job["status"] == "failed"
    assert job["failed_step"] == "PackAndShip"
    assert job["error"] == "PackAndShip failed: carrier down"
    assert job["result"]["order_id"] == "ord_7"
    assert "password" not in job["result"]


def test_batch_starts_independent_jobs(client, monkeypatch):
    monkeypatch.setattr(MainFlow, "run_order_lifecycle", fake_success({}))

    response = client.post(
        f"{JOBS}/batch", json={"count": 3, "params": {"stop": "Login"}}
    )
    jobs = [wait_for(client, j["id"]) for j in response.json()]

    assert response.status_code == 202
    assert len({j["id"] for j in jobs}) == 3
    assert {j["status"] for j in jobs} == {"succeeded"}
    listed = client.get("/api/jobs", params={"status": "succeeded"}).json()
    assert {j["id"] for j in jobs} <= {j["id"] for j in listed}


@pytest.mark.parametrize(
    ("path", "body", "message"),
    [
        (JOBS, {"start": "Nope"}, "Unknown start step 'Nope'"),
        (JOBS, {"start": "SubmitOrder", "stop": "Login"}, "comes before"),
        (
            f"{JOBS}/batch",
            {"count": 2, "params": {"order_id": "ord_1"}},
            "can't resume one order_id more than once",
        ),
    ],
)
def test_impossible_requests_are_422_before_any_job(
    client, path, body, message
):
    before = len(client.get("/api/jobs").json())

    response = client.post(path, json=body)

    assert response.status_code == 422
    assert message in response.json()["error"]
    assert len(client.get("/api/jobs").json()) == before


def test_batch_count_is_bounded(client):
    assert client.post(f"{JOBS}/batch", json={"count": 0}).status_code == 422
    assert client.post(f"{JOBS}/batch", json={"count": 101}).status_code == 422


def test_unknown_job_is_404(client):
    response = client.get("/api/jobs/job_missing")

    assert response.status_code == 404


def test_unhandled_error_returns_error_and_trace_id(client, monkeypatch):
    def boom(self, status=None):
        raise RuntimeError("store exploded")

    monkeypatch.setattr(JobManager, "list_jobs", boom)

    response = client.get("/api/jobs")

    assert response.status_code == 500
    assert response.json()["error"] == "RuntimeError: store exploded"
    assert response.json()["trace_id"]


# ── SDK ─────────────────────────────────────────────────────────────


def job(status: JobStatus, **fields) -> Job:
    return Job(
        id="job_1",
        flow="order_lifecycle",
        status=status,
        created_at="2026-12-04T00:00:00Z",
        **fields,
    )


def test_result_of_succeeded_job_is_the_model():
    model = OrderLifecycleFactory().create(order_id="ord_7")
    done = job(JobStatus.SUCCEEDED, result=model.model_dump(mode="json"))

    assert result_of(done).order_id == "ord_7"


def test_result_of_failed_job_raises_with_partial_model():
    failed = job(
        JobStatus.FAILED,
        failed_step="PackAndShip",
        error="PackAndShip failed: x",
        result={"order_id": "ord_7"},
    )

    with pytest.raises(FlowFailedError) as caught:
        result_of(failed)

    assert caught.value.step == "PackAndShip"
    assert caught.value.model == {"order_id": "ord_7"}
    assert isinstance(caught.value, ResponseException)


def make_response(status: int, content: bytes) -> Response:
    response = Response()
    response.status_code = status
    response._content = content
    return response


def test_service_client_returns_body_on_success():
    body = ServiceClient._check_response(make_response(200, b'{"a": 1}'))

    assert body == {"a": 1}


@pytest.mark.parametrize(
    ("status", "content", "message"),
    [
        (500, b'{"error": "boom", "trace_id": "t"}', "boom"),
        (422, b'{"detail": [{"msg": "bad"}]}', "QEP Service returned 422"),
        (404, b'{"detail": "Job x not found"}', "QEP Service returned 404"),
        (502, b"<html>Bad gateway</html>", "non-JSON 502"),
    ],
)
def test_service_client_raises_on_errors(status, content, message):
    with pytest.raises(ResponseException, match=message):
        ServiceClient._check_response(make_response(status, content))


@pytest.mark.parametrize(
    ("env_value", "expected"),
    [
        ("localhost", "http://localhost:5000"),
        ("http://qep-service:5000/", "http://qep-service:5000"),
    ],
)
def test_service_url_resolution(monkeypatch, env_value, expected):
    monkeypatch.setenv("QEP_SERVICE_URL", env_value)

    assert ServiceClient()._url == expected
