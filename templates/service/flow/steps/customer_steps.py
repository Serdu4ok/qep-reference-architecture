"""Steps 1–5: log in and set up a customer the order will belong to."""

import asyncio
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from core.cache.auth_cache import AuthCache
from core.commands.base_command import BaseCommand
from core.models.customer import AddressDetails
from core.models.order import OrderLifecycle

if TYPE_CHECKING:
    from src.main_api import MainApi

# Don't reuse a token that expires within this many seconds.
TOKEN_REUSE_MARGIN_SECONDS = 60

# One login at a time per user, so 10 concurrent runs log in once and
# the other 9 reuse the cached token. Keyed by event loop too: asyncio
# locks belong to the loop that created them.
_login_locks: dict[tuple[int, str], asyncio.Lock] = {}


def _login_lock(key: str) -> asyncio.Lock:
    loop_id = id(asyncio.get_running_loop())
    return _login_locks.setdefault((loop_id, key), asyncio.Lock())


def _expires_soon(session: dict) -> bool:
    expires_at = datetime.fromisoformat(
        session["expires_at"].replace("Z", "+00:00")
    )
    remaining = expires_at - datetime.now(timezone.utc)
    return remaining.total_seconds() < TOKEN_REUSE_MARGIN_SECONDS


async def _reuse(client: "MainApi", session: dict | None) -> bool:
    """Use a cached session if it's fresh and the backend accepts it.

    The `/auth/me` check costs one cheap call but means a backend that
    restarted (and forgot its tokens) never breaks a run.
    """
    if not session or _expires_soon(session):
        return False
    client.set_token(session["access_token"])
    if "username" in await client.auth.me(is_neg=True):
        return True
    client.set_token(None)
    return False


class Login(BaseCommand):
    """Log in — or reuse a token another run cached (ADR 0005)."""

    step_name = "Login"
    requires = ("username", "password")

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return client.get_token() is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        cache = AuthCache()
        key = model.username
        async with _login_lock(key):
            if await _reuse(client, cache.get(key)):
                return
            session = await client.auth.login(model.username, model.password)
            cache.set(key, session)
            client.set_token(session["access_token"])


class CreateCustomer(BaseCommand):
    step_name = "CreateCustomer"
    requires = ("customer",)
    produces = ("customer_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return model.customer_id is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        details = model.customer
        customer = await client.customers.create_customer(
            details.first_name, details.last_name, details.email, details.phone
        )
        model.customer_id = customer["id"]


async def _add_address(
    client: "MainApi", customer_id: str, address: AddressDetails
) -> str:
    created = await client.customers.add_address(
        customer_id,
        address.type,
        address.line1,
        address.city,
        address.postal_code,
        address.country,
    )
    return created["id"]


class AddShippingAddress(BaseCommand):
    step_name = "AddShippingAddress"
    requires = ("customer_id", "shipping_address")
    produces = ("shipping_address_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return model.shipping_address_id is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        model.shipping_address_id = await _add_address(
            client, model.customer_id, model.shipping_address
        )


class AddBillingAddress(BaseCommand):
    step_name = "AddBillingAddress"
    requires = ("customer_id", "billing_address")
    produces = ("billing_address_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return model.billing_address_id is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        model.billing_address_id = await _add_address(
            client, model.customer_id, model.billing_address
        )


class AddPaymentMethod(BaseCommand):
    step_name = "AddPaymentMethod"
    requires = ("customer_id",)
    produces = ("payment_method_id",)

    def is_done(self, client: "MainApi", model: OrderLifecycle) -> bool:
        return model.payment_method_id is not None

    async def execute(self, client: "MainApi", model: OrderLifecycle) -> None:
        method = await client.customers.add_payment_method(
            model.customer_id,
            model.payment_method_type,
            model.payment_method_label,
        )
        model.payment_method_id = method["id"]
