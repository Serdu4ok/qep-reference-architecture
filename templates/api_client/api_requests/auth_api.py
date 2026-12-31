from typing import Dict, Optional

from api_client.payloads.auth_payload import AuthPayload


class AuthAPI:
    """
    One {Domain}API class per area (here: Auth). Each method builds a
    payload via self._payload, then awaits self._rest(payload, is_neg).
    """

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = AuthPayload

    async def login(
        self,
        username: str,
        password: str,
        expires_in_mins: Optional[int] = None,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.login(username, password, expires_in_mins)
        return await self._rest(payload, is_neg)

    async def refresh(self, refresh_token: str, is_neg: bool = False) -> Dict:
        return await self._rest(self._payload.refresh(refresh_token), is_neg)

    async def logout(self, is_neg: bool = False) -> None:
        return await self._rest(self._payload.logout(), is_neg)

    async def me(self, is_neg: bool = False) -> Dict:
        return await self._rest(self._payload.me(), is_neg)
