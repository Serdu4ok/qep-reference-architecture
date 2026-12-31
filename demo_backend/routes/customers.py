from fastapi import APIRouter, Depends, Request

from demo_backend.deps import (
    current_user,
    fail_if_injected,
    get_store,
    simulate_latency,
)
from demo_backend.errors import DemoError
from demo_backend.models import (
    Address,
    AddressCreate,
    Customer,
    CustomerCreate,
    PaymentMethod,
    PaymentMethodCreate,
)

router = APIRouter(
    prefix="/customers",
    tags=["Customers"],
    dependencies=[Depends(current_user)],
)


@router.post("", status_code=201, response_model=Customer)
async def create_customer(body: CustomerCreate, request: Request) -> Customer:
    store = get_store(request)
    await simulate_latency(request, "create_customer")
    fail_if_injected(request, "create_customer", body.email)
    async with store.lock:
        email = body.email.lower()
        if any(c.email.lower() == email for c in store.customers.values()):
            raise DemoError(
                409, "Customer with this email already exists", email=email
            )
        customer = Customer(
            id=store.next_id("cus"),
            created_at=store.now(),
            **body.model_dump(),
        )
        store.customers[customer.id] = customer
        return customer


@router.get("/{customer_id}", response_model=Customer)
async def get_customer(customer_id: str, request: Request) -> Customer:
    return get_store(request).get_customer(customer_id)


@router.post(
    "/{customer_id}/addresses", status_code=201, response_model=Address
)
async def add_address(
    customer_id: str, body: AddressCreate, request: Request
) -> Address:
    store = get_store(request)
    store.get_customer(customer_id)
    await simulate_latency(request, "add_address")
    fail_if_injected(request, "add_address", f"{customer_id}:{body.type}")
    address = Address(id=store.next_id("adr"), **body.model_dump())
    store.get_customer(customer_id).addresses.append(address)
    return address


@router.post(
    "/{customer_id}/payment-methods",
    status_code=201,
    response_model=PaymentMethod,
)
async def add_payment_method(
    customer_id: str, body: PaymentMethodCreate, request: Request
) -> PaymentMethod:
    store = get_store(request)
    store.get_customer(customer_id)
    await simulate_latency(request, "add_payment_method")
    fail_if_injected(request, "add_payment_method", customer_id)
    method = PaymentMethod(id=store.next_id("pm"), **body.model_dump())
    store.get_customer(customer_id).payment_methods.append(method)
    return method
