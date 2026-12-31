import os
from typing import Any, Dict, List

import requests
from requests import Response

from core.exceptions import ResponseException

DEFAULT_SERVICE_PORT = 5000
# Every QEP Service call is short: long flows run as jobs and are polled.
DEFAULT_TIMEOUT_SECONDS = 30


class ServiceClient:
    """
    Base HTTP client for calling the running QEP Service.

    Subclass this per domain (Service{Domain}) rather than issuing raw
    `requests` calls — this centralizes error handling.

    QEP_SERVICE_URL may be a full URL (`http://qep-service:5000`) or a
    bare host (`localhost`), in which case `http://` and port 5000 are
    added. QEP_SERVICE_TIMEOUT_SECONDS bounds each HTTP call.
    """

    def __init__(self) -> None:
        url = os.environ.get("QEP_SERVICE_URL", "localhost").rstrip("/")
        if "://" not in url:
            url = f"http://{url}:{DEFAULT_SERVICE_PORT}"
        self._url = url
        self._timeout = float(
            os.environ.get(
                "QEP_SERVICE_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS
            )
        )

    @staticmethod
    def _check_response(response: Response) -> List | Dict:
        try:
            body: Any = response.json()
        except ValueError as exc:
            raise ResponseException(
                f"QEP Service returned non-JSON {response.status_code}: "
                f"{response.text[:200]}"
            ) from exc
        if isinstance(body, dict) and body.get("error"):
            raise ResponseException(body["error"])
        if not response.ok:
            # e.g. 404 {"detail": "Job ... not found"} or FastAPI's 422
            # validation errors {"detail": [...]}
            raise ResponseException(
                f"QEP Service returned {response.status_code}: {body}"
            )
        return body

    def get(self, path: str) -> List | Dict:
        r = requests.get(url=f"{self._url}{path}", timeout=self._timeout)
        return self._check_response(r)

    def post(self, path: str, data: Dict | None = None) -> List | Dict:
        r = requests.post(
            url=f"{self._url}{path}", timeout=self._timeout, json=data
        )
        return self._check_response(r)
