from typing import Any, Dict, Optional

from api_client.payloads.base import Payload


class CustomerPayload:
    """Pure-function payload builders for the Customers area — no I/O."""

    @staticmethod
    def create_customer(
        first_name: str,
        last_name: str,
        email: str,
        phone: Optional[str] = None,
    ) -> Payload:
        body: Dict[str, Any] = {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
        }
        if phone is not None:
            body["phone"] = phone
        return Payload("POST", "/customers", json=body)

    @staticmethod
    def get_customer(customer_id: str) -> Payload:
        return Payload("GET", f"/customers/{customer_id}")

    @staticmethod
    def add_address(
        customer_id: str,
        address_type: str,
        line1: str,
        city: str,
        postal_code: str,
        country: str,
    ) -> Payload:
        body = {
            "type": address_type,
            "line1": line1,
            "city": city,
            "postal_code": postal_code,
            "country": country,
        }
        return Payload("POST", f"/customers/{customer_id}/addresses", json=body)

    @staticmethod
    def add_payment_method(
        customer_id: str, method_type: str, label: str
    ) -> Payload:
        body = {"type": method_type, "label": label}
        return Payload(
            "POST", f"/customers/{customer_id}/payment-methods", json=body
        )
