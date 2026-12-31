"""Request bodies, stored entities, and responses for the demo backend."""

from datetime import datetime
from enum import StrEnum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class OrderStatus(StrEnum):
    """
    Every state an order passes through. `*_REVIEW`, `*_RESERVING`,
    `INVOICING`, `PACKING`, and `OUT_FOR_DELIVERY` are in-progress states
    of background steps — clients must poll until they move on.
    """

    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    RISK_REVIEW = "RISK_REVIEW"
    RISK_APPROVED = "RISK_APPROVED"
    PAYMENT_AUTHORIZED = "PAYMENT_AUTHORIZED"
    INVENTORY_RESERVING = "INVENTORY_RESERVING"
    INVENTORY_RESERVED = "INVENTORY_RESERVED"
    INVOICING = "INVOICING"
    INVOICED = "INVOICED"
    PACKING = "PACKING"
    PACKED = "PACKED"
    SHIPPED = "SHIPPED"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"


# ── Auth ────────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    username: str
    password: str
    expires_in_mins: Optional[int] = Field(default=None, ge=1, le=24 * 60)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    username: str


# ── Customers ───────────────────────────────────────────────────────


class AddressCreate(BaseModel):
    type: Literal["shipping", "billing"]
    line1: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=2, max_length=12)
    country: str = Field(pattern=r"^[A-Z]{2}$")


class Address(AddressCreate):
    id: str


class PaymentMethodCreate(BaseModel):
    # Method *types* only — the demo never accepts card numbers.
    type: Literal["invoice", "wallet", "bank_transfer"]
    label: str = Field(min_length=1, max_length=50)


class PaymentMethod(PaymentMethodCreate):
    id: str


class CustomerCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: Optional[str] = Field(default=None, max_length=30)


class Customer(CustomerCreate):
    id: str
    created_at: datetime
    addresses: list[Address] = Field(default_factory=list)
    payment_methods: list[PaymentMethod] = Field(default_factory=list)


# ── Catalog ─────────────────────────────────────────────────────────


class Product(BaseModel):
    id: str
    sku: str
    title: str
    price: float
    stock: int


# ── Orders ──────────────────────────────────────────────────────────


class OrderCreate(BaseModel):
    customer_id: str
    shipping_address_id: str
    billing_address_id: str
    payment_method_id: str


class ItemCreate(BaseModel):
    product_id: str
    quantity: int = Field(ge=1, le=10)


class PromotionApply(BaseModel):
    code: str = Field(min_length=1, max_length=30)


class OrderItem(BaseModel):
    product_id: str
    title: str
    unit_price: float
    quantity: int
    line_total: float


class PaymentInfo(BaseModel):
    authorization_id: Optional[str] = None
    authorized_amount: Optional[float] = None
    captured: bool = False


class PendingOperation(BaseModel):
    """A background step in progress; poll the order until it clears."""

    step: str
    started_at: datetime
    ready_at: datetime


class HistoryEntry(BaseModel):
    status: OrderStatus
    at: datetime
    note: Optional[str] = None


class StepError(BaseModel):
    """Why the most recent attempt at a step failed (cleared on success)."""

    step: str
    message: str
    at: datetime


class Order(BaseModel):
    id: str
    customer_id: str
    shipping_address_id: str
    billing_address_id: str
    payment_method_id: str
    status: OrderStatus = OrderStatus.DRAFT
    items: list[OrderItem] = Field(default_factory=list)
    promotion_code: Optional[str] = None
    subtotal: float = 0.0
    discount: float = 0.0
    total: float = 0.0
    risk_score: Optional[int] = None
    payment: PaymentInfo = Field(default_factory=PaymentInfo)
    invoice_id: Optional[str] = None
    tracking_number: Optional[str] = None
    pending: Optional[PendingOperation] = None
    last_error: Optional[StepError] = None
    history: list[HistoryEntry] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
