from core.models.base_entity import BaseEntity


class Product(BaseEntity):
    id: str
    sku: str
    title: str
    price: float
    stock: int
