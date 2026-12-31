from fastapi import APIRouter, Depends, Request

from demo_backend.deps import current_user, get_store, simulate_latency
from demo_backend.models import Product

router = APIRouter(
    prefix="/catalog", tags=["Catalog"], dependencies=[Depends(current_user)]
)


@router.get("/products", response_model=list[Product])
async def list_products(request: Request) -> list[Product]:
    await simulate_latency(request, "list_products")
    return list(get_store(request).products.values())


@router.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: str, request: Request) -> Product:
    return get_store(request).get_product(product_id)
