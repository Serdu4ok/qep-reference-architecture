from api_client.payloads.base import Payload


class FulfilmentPayload:
    """Pure-function payload builders for the Fulfilment area — no I/O."""

    @staticmethod
    def reserve_inventory(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/inventory/reservation")

    @staticmethod
    def start_shipment(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/shipment")

    @staticmethod
    def start_delivery(order_id: str) -> Payload:
        return Payload("POST", f"/orders/{order_id}/delivery")
