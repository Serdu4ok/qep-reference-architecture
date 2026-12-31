from typing import Dict, Optional

from api_client.payloads.customer_payload import CustomerPayload


class CustomerAPI:
    """Customers area: customers, their addresses and payment methods."""

    def __init__(self, api_client) -> None:
        self._rest = api_client.rest_request
        self._payload = CustomerPayload

    async def create_customer(
        self,
        first_name: str,
        last_name: str,
        email: str,
        phone: Optional[str] = None,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.create_customer(
            first_name, last_name, email, phone
        )
        return await self._rest(payload, is_neg)

    async def get_customer(self, customer_id: str, is_neg: bool = False):
        payload = self._payload.get_customer(customer_id)
        return await self._rest(payload, is_neg)

    async def add_address(
        self,
        customer_id: str,
        address_type: str,
        line1: str,
        city: str,
        postal_code: str,
        country: str,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.add_address(
            customer_id, address_type, line1, city, postal_code, country
        )
        return await self._rest(payload, is_neg)

    async def add_payment_method(
        self,
        customer_id: str,
        method_type: str,
        label: str,
        is_neg: bool = False,
    ) -> Dict:
        payload = self._payload.add_payment_method(
            customer_id, method_type, label
        )
        return await self._rest(payload, is_neg)
