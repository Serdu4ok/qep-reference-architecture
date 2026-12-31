"""In-memory state for the demo backend.

Everything lives in process memory and is lost on restart — this is a
system to test *against*, not a reference for how to persist data.
"""

import asyncio
import itertools
import random
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from demo_backend.catalog_data import seed_products
from demo_backend.config import Settings
from demo_backend.errors import DemoError
from demo_backend.models import (
    Customer,
    Order,
    OrderStatus,
    Product,
    TokenResponse,
)


def to_datetime(timestamp: float) -> datetime:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


@dataclass
class BackgroundPlan:
    """When each milestone of a running background step becomes due."""

    step: str
    due: list[tuple[float, OrderStatus]]
    fail: bool


class Store:
    """
    All entities plus the clock and randomness they depend on.

    `clock` and `rng` are injectable so tests can fast-forward time and
    get deterministic values without sleeping.
    """

    def __init__(
        self,
        settings: Settings,
        clock: Callable[[], float],
        rng: random.Random,
    ) -> None:
        self.settings = settings
        self.clock = clock
        self.rng = rng
        # Guards read-check-write sections that span an await.
        self.lock = asyncio.Lock()
        self.reset()

    def reset(self) -> None:
        self._counters: dict[str, itertools.count] = {}
        self.customers: dict[str, Customer] = {}
        self.orders: dict[str, Order] = {}
        self.products: dict[str, Product] = {p.id: p for p in seed_products()}
        self.plans: dict[str, BackgroundPlan] = {}
        self._access_tokens: dict[str, tuple[str, float]] = {}
        self._refresh_tokens: dict[str, str] = {}
        self._failed_once: set[tuple[str, str]] = set()

    # ── ids and time ─────────────────────────────────────────────────

    def now(self) -> datetime:
        return to_datetime(self.clock())

    def next_number(self, prefix: str) -> int:
        counter = self._counters.setdefault(prefix, itertools.count(1))
        return next(counter)

    def next_id(self, prefix: str) -> str:
        return f"{prefix}_{self.next_number(prefix)}"

    # ── auth ─────────────────────────────────────────────────────────

    def issue_tokens(self, username: str, ttl_seconds: int) -> TokenResponse:
        access = secrets.token_urlsafe(24)
        refresh = secrets.token_urlsafe(24)
        expires_at = self.clock() + ttl_seconds
        self._access_tokens[access] = (username, expires_at)
        self._refresh_tokens[refresh] = username
        return TokenResponse(
            access_token=access,
            refresh_token=refresh,
            expires_at=to_datetime(expires_at),
            username=username,
        )

    def refresh(self, refresh_token: str) -> TokenResponse:
        """Rotate: the old refresh token stops working after one use."""
        username = self._refresh_tokens.pop(refresh_token, None)
        if username is None:
            raise DemoError(401, "Invalid refresh token")
        ttl = self.settings.token_ttl_minutes * 60
        return self.issue_tokens(username, ttl)

    def user_for(self, access_token: str) -> str | None:
        entry = self._access_tokens.get(access_token)
        if entry is None:
            return None
        username, expires_at = entry
        if expires_at <= self.clock():
            del self._access_tokens[access_token]
            return None
        return username

    def revoke(self, access_token: str) -> None:
        self._access_tokens.pop(access_token, None)

    # ── lookups ──────────────────────────────────────────────────────

    def get_customer(self, customer_id: str) -> Customer:
        customer = self.customers.get(customer_id)
        if customer is None:
            raise DemoError(404, f"Customer {customer_id} not found")
        return customer

    def get_product(self, product_id: str) -> Product:
        product = self.products.get(product_id)
        if product is None:
            raise DemoError(404, f"Product {product_id} not found")
        return product

    def get_order(self, order_id: str) -> Order:
        """Raw lookup. Routes use lifecycle.load_order, which also
        applies any background progress that has become due."""
        order = self.orders.get(order_id)
        if order is None:
            raise DemoError(404, f"Order {order_id} not found")
        return order

    # ── failure injection ────────────────────────────────────────────

    def should_fail(self, step: str, key: str) -> bool:
        """
        True when DEMO_FAIL_STEP targets this step. In `once` mode each
        entity (`key`, e.g. an order id) fails only on its first
        attempt, so retrying or resuming the flow succeeds.
        """
        if self.settings.fail_step != step:
            return False
        if self.settings.fail_mode == "always":
            return True
        marker = (step, key)
        if marker in self._failed_once:
            return False
        self._failed_once.add(marker)
        return True
