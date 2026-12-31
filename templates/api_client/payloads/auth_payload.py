from typing import Optional

from api_client.payloads.base import Payload


class AuthPayload:
    """Pure-function payload builders for the Auth area — no I/O."""

    @staticmethod
    def login(
        username: str, password: str, expires_in_mins: Optional[int] = None
    ) -> Payload:
        body = {"username": username, "password": password}
        if expires_in_mins is not None:
            body["expires_in_mins"] = expires_in_mins
        return Payload("POST", "/auth/login", json=body)

    @staticmethod
    def refresh(refresh_token: str) -> Payload:
        return Payload(
            "POST", "/auth/refresh", json={"refresh_token": refresh_token}
        )

    @staticmethod
    def logout() -> Payload:
        return Payload("POST", "/auth/logout")

    @staticmethod
    def me() -> Payload:
        return Payload("GET", "/auth/me")
