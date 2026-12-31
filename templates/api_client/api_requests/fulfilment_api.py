from typing import Dict

from api_client.payloads.fulfilment_payload import FulfilmentPayload


class FulfilmentAPI:
    """
    Fulfilment area: inventory, packing/shipping, delivery. All three
    are background steps (202 Accepted) — poll the order afterwards.
    """

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = FulfilmentPayload

    async def reserve_inventory(
        self, order_id: str, is_neg: bool = False
    ) -> Dict:
        payload = self._payload.reserve_inventory(order_id)
        return await self._rest(payload, is_neg)

    async def start_shipment(self, order_id: str, is_neg: bool = False) -> Dict:
        payload = self._payload.start_shipment(order_id)
        return await self._rest(payload, is_neg)

    async def start_delivery(self, order_id: str, is_neg: bool = False) -> Dict:
        payload = self._payload.start_delivery(order_id)
        return await self._rest(payload, is_neg)
