import os
from typing import Any

import httpx

from api_client.payloads.base import Payload
from core.exceptions import ResponseException
from src.logger import get_logger

logger = get_logger("api_support")

DEFAULT_TIMEOUT_SECONDS = 30.0


class ApiSupport:
    """
    Shared REST client injected into every domain *API class.

    Do not add domain logic here — this is stable infrastructure.
    Extend it only if the transport layer itself changes (e.g. swapping
    the HTTP library, adding retries).

    Usage:
        api_client = ApiSupport()
        api_client.set_token(access_token)
        auth_api = AuthAPI(api_client)

    `transport` exists for offline tests: pass an `httpx.MockTransport`
    to exercise this class without a network.
    """

    def __init__(
        self,
        api_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_url: str = api_url or os.environ.get("API_URL", "")
        self._token: str | None = None
        self._timeout = timeout
        self._transport = transport

    def set_token(self, token: str | None) -> None:
        self._token = token

    def get_token(self) -> str | None:
        return self._token

    def clear_session(self) -> None:
        self._token = None

    def _get_async_client(self) -> httpx.AsyncClient:
        headers = (
            {"Authorization": f"Bearer {self._token}"} if self._token else {}
        )
        return httpx.AsyncClient(
            base_url=self._api_url,
            headers=headers,
            timeout=self._timeout,
            transport=self._transport,
        )

    @staticmethod
    def _error_body(response: httpx.Response) -> Any:
        """
        Parse an error response for is_neg callers.

        Backends don't always return JSON errors (HTML proxy pages,
        empty 502s), so fall back to a dict with the raw text instead of
        crashing inside the error path.
        """
        try:
            return response.json()
        except ValueError:
            return {
                "status_code": response.status_code,
                "text": response.text,
            }

    async def rest_request(
        self,
        payload: Payload,
        is_neg: bool = False,
    ) -> Any:
        """
        Execute a REST request and return the parsed JSON response.

        is_neg=True returns the HTTP error body as data instead of
        raising — used by negative tests. Transport failures (DNS,
        timeouts, refused connections) always raise: they mean the test
        environment is broken, not that the API rejected the request.
        """
        try:
            async with self._get_async_client() as client:
                response = await client.request(
                    payload.method,
                    payload.path,
                    json=payload.json,
                    params=payload.params,
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            body = self._error_body(exc.response)
            if is_neg:
                return body
            # Include the backend's own message — it's what explains
            # *why* a step was rejected (e.g. a 409 state conflict).
            raise ResponseException(
                f"{payload.method} {payload.path} -> "
                f"{exc.response.status_code}: {body}"
            ) from exc
        except httpx.RequestError as exc:
            logger.error("%s %s failed: %s", payload.method, payload.path, exc)
            raise ResponseException(
                f"{payload.method} {payload.path} failed: {exc!r}"
            ) from exc
        if not response.content:
            return None  # e.g. 204 No Content
        return response.json()
