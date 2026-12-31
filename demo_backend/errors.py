"""One error type for every business-rule failure in the demo backend."""

from typing import Any


class DemoError(Exception):
    """
    Rendered as `{"message": ..., **extra}` with the given HTTP status.

    Using one JSON shape for every 4xx/5xx keeps QEP's `is_neg`
    assertions simple: `assert error["message"] == "..."`.
    """

    def __init__(self, status_code: int, message: str, **extra: Any):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.extra = extra
