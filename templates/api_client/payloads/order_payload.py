from api_client.payloads.base import Payload


class OrderPayload:
    """Pure-function payload builders for the Orders area — no I/O."""

    @staticmethod
    def create_order(
        customer_id: str,
        shipping_address_id: str,
        billing_address_id: str,
        payment_method_id: str,
    ) -> Payload:
        body = {
            "customer_id": customer_id,
            "shipping_address_id": shipping_address_id,
            "billing_address_id": billing_address_id,
            "payment_method_id": payment_method_id,
        }
        return Payload("POST", "/orders", json=body)

    @staticmethod
    def get_order(order_id: str) -> Payload:
        return Payload("GET", f"/orders/{order_id}")

    @staticmethod
    def add_item(order_id: str, product_id: str, quantity: int) -> Payload:
        body = {"product_id": product_id, "quantity": quantity}
        return Payload("POST", f"/orders/{order_id}/items", json=body)

    @staticmethod
    def apply_promotion(order_id: str, code: str) -> Payload:
        return Payload(
            "POST", f"/orders/{order_id}/promotion", json={"code": code}
        )

    @staticmethod
    def submit_order(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/submit")
