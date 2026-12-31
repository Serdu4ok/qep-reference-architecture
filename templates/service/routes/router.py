from fastapi import APIRouter

from service.routes import (
    cache_routes,
    job_routes,
    order_routes,
    public_routes,
)

api_router = APIRouter()

api_router.include_router(public_routes.router)
api_router.include_router(cache_routes.router, tags=["Cache"])
api_router.include_router(order_routes.router, tags=["Orders"])
api_router.include_router(job_routes.router, tags=["Jobs"])
