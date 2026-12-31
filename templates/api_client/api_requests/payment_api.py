from typing import Dict

from api_client.payloads.payment_payload import PaymentPayload


class PaymentAPI:
    """
    Payments area: risk check, authorization, invoicing.

    `start_*` methods begin a background step on the backend (202
    Accepted) and return immediately — poll the order to see it finish.
    """

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = PaymentPayload

    async def start_risk_check(
        self, order_id: str, is_neg: bool = False
    ) -> Dict:
        payload = self._payload.start_risk_check(order_id)
        return await self._rest(payload, is_neg)

    async def authorize_payment(
        self, order_id: str, is_neg: bool = False
    ) -> Dict:
        payload = self._payload.authorize_payment(order_id)
        return await self._rest(payload, is_neg)

    async def start_invoice(self, order_id: str, is_neg: bool = False):
        payload = self._payload.start_invoice(order_id)
        return await self._rest(payload, is_neg)
