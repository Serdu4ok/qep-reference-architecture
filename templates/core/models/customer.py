from typing import Literal, Optional

from core.models.base_entity import BaseEntity

AddressType = Literal["shipping", "billing"]
PaymentMethodType = Literal["invoice", "wallet", "bank_transfer"]


class CustomerDetails(BaseEntity):
    """The data needed to create a customer — built by CustomerFactory."""

    first_name: str
    last_name: str
    email: str
    phone: Optional[str] = None


class AddressDetails(BaseEntity):
    """The data needed to add an address — built by AddressFactory."""

    type: AddressType
    line1: str
    city: str
    postal_code: str
    country: str


class Address(AddressDetails):
    id: str


class PaymentMethod(BaseEntity):
    id: str
    type: PaymentMethodType
    label: str
