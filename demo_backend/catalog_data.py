"""Static product catalog the demo backend starts with."""

from demo_backend.models import Product

# Stock is large on purpose: hundreds of concurrent demo orders should
# never run out unless a test sets it up to.
DEFAULT_STOCK = 100_000

_PRODUCTS: tuple[tuple[str, str, float], ...] = (
    ("KB-100", "Mechanical keyboard", 89.00),
    ("HUB-7", "USB-C hub, 7 ports", 39.50),
    ("MON-27", "27-inch monitor", 249.99),
    ("HP-NC2", "Noise-cancelling headphones", 179.00),
    ("LS-AL", "Aluminium laptop stand", 45.00),
    ("CAM-HD", "1080p webcam", 59.90),
    ("MS-WL", "Wireless mouse", 24.99),
    ("LMP-LED", "LED desk lamp", 32.00),
)


def seed_products() -> list[Product]:
    return [
        Product(
            id=f"prd_{index}",
            sku=sku,
            title=title,
            price=price,
            stock=DEFAULT_STOCK,
        )
        for index, (sku, title, price) in enumerate(_PRODUCTS, start=1)
    ]
