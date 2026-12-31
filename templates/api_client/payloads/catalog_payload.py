from api_client.payloads.base import Payload


class CatalogPayload:
    """Pure-function payload builders for the Catalog area — no I/O."""

    @staticmethod
    def list_products() -> Payload:
        return Payload("GET", "/catalog/products")

    @staticmethod
    def get_product(product_id: str) -> Payload:
        return Payload("GET", f"/catalog/products/{product_id}")
