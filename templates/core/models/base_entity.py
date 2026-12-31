from pydantic import BaseModel


class BaseEntity(BaseModel):
    """
    Root model for all domain entities in QEP.

    Subclass this to define your domain objects:

        class Order(BaseEntity):
            order_id: str
            status: str
            amount: float
    """

    model_config = {"extra": "allow"}
