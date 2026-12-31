from typing import Dict

from api_client.payloads.order_payload import OrderPayload


class OrderAPI:
    """Orders area: creating an order and its DRAFT-stage steps."""

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = OrderPayload

    async def create_order(
        self,
        customer_id: str,
        shipping_address_id: str,
        billing_address_id: str,
        payment_method_id: str,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.create_order(
            customer_id,
            shipping_address_id,
            billing_address_id,
            payment_method_id,
        )
        return await self._rest(payload, is_neg)

    async def get_order(self, order_id: str, is_neg: bool = False) -> Dict:
        return await self._rest(self._payload.get_order(order_id), is_neg)

    async def add_item(
        self,
        order_id: str,
        product_id: str,
        quantity: int,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.add_item(order_id, product_id, quantity)
        return await self._rest(payload, is_neg)

    async def apply_promotion(
        self, order_id: str, code: str, is_neg: bool = False
    ) -> Dict:
        payload = self._payload.apply_promotion(order_id, code)
        return await self._rest(payload, is_neg)

    async def submit_order(self, order_id: str, is_neg: bool = False) -> Dict:
        return await self._rest(self._payload.submit_order(order_id), is_neg)
