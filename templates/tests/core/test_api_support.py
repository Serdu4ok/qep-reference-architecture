"""ApiSupport behaviour, run offline through httpx.MockTransport."""

import httpx
import pytest

from api_client.api_support import ApiSupport
from api_client.payloads.base import Payload
from core.exceptions import ResponseException

BASE_URL = "https://api.test"


def make_client(handler) -> ApiSupport:
    return ApiSupport(api_url=BASE_URL, transport=httpx.MockTransport(handler))


async def test_success_returns_parsed_json_and_sends_request_parts():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.content
        return httpx.Response(200, json={"ok": True})

    client = make_client(handler)
    payload = Payload("POST", "/things", json={"a": 1}, params={"q": "x"})

    assert await client.rest_request(payload) == {"ok": True}
    assert seen["url"] == f"{BASE_URL}/things?q=x"
    assert seen["body"] == b'{"a":1}'


async def test_bearer_header_only_sent_when_token_set():
    headers = []

    def handler(request: httpx.Request) -> httpx.Response:
        headers.append(request.headers.get("Authorization"))
        return httpx.Response(200, json={})

    client = make_client(handler)
    await client.rest_request(Payload("GET", "/me"))
    client.set_token("abc")
    await client.rest_request(Payload("GET", "/me"))
    client.clear_session()
    await client.rest_request(Payload("GET", "/me"))

    assert headers == [None, "Bearer abc", None]


async def test_http_error_raises_with_backend_message():
    client = make_client(
        lambda _r: httpx.Response(409, json={"message": "wrong state"})
    )

    with pytest.raises(ResponseException, match="409.*wrong state"):
        await client.rest_request(Payload("POST", "/orders/1/submit"))


async def test_empty_response_returns_none():
    client = make_client(lambda _r: httpx.Response(204))

    assert await client.rest_request(Payload("POST", "/auth/logout")) is None


async def test_is_neg_returns_json_error_body():
    body = {"message": "Invalid credentials"}
    client = make_client(lambda _r: httpx.Response(400, json=body))

    result = await client.rest_request(Payload("GET", "/x"), is_neg=True)

    assert result == body


async def test_is_neg_falls_back_to_text_for_non_json_errors():
    client = make_client(
        lambda _r: httpx.Response(502, text="<html>Bad gateway</html>")
    )

    result = await client.rest_request(Payload("GET", "/x"), is_neg=True)

    assert result == {"status_code": 502, "text": "<html>Bad gateway</html>"}


@pytest.mark.parametrize("is_neg", [False, True])
async def test_transport_errors_always_raise(is_neg):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = make_client(handler)

    with pytest.raises(ResponseException, match="GET /x failed"):
        await client.rest_request(Payload("GET", "/x"), is_neg=is_neg)
