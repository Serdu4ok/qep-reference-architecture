from api_client.payloads.base import Payload


class PaymentPayload:
    """Pure-function payload builders for the Payments area — no I/O."""

    @staticmethod
    def start_risk_check(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/risk-check")

    @staticmethod
    def authorize_payment(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/payment/authorize")

    @staticmethod
    def start_invoice(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/invoice")
