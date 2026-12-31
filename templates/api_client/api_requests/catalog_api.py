from typing import Dict, List

from api_client.payloads.catalog_payload import CatalogPayload


class CatalogAPI:
    """Catalog area: static reference data (products)."""

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = CatalogPayload

    async def list_products(self, is_neg: bool = False) -> List[Dict]:
        return await self._rest(self._payload.list_products(), is_neg)

    async def get_product(self, product_id: str, is_neg: bool = False):
        payload = self._payload.get_product(product_id)
        return await self._rest(payload, is_neg)
