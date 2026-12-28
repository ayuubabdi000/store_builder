"""What the store in a sandbox may read: its own public catalog, and nothing else (NFR-005).

The sandbox has no network and no key. Store Builder reads the catalog for it, only ever for the
one store that the sandbox was started for.
"""

import json
import re
from typing import Any

from pydantic import TypeAdapter

from store_builder.commerce.product_reviews import PublicReview
from store_builder.commerce.storefront_routes import (
    PublicProduct,
    find_product,
    public_products,
    public_selling,
    reviews_at,
)
from store_builder.core.database import StoreData
from store_builder.core.errors import AppError
from store_builder.images.storage import find_public_image

ADDRESS = re.compile(
    r"/storefront/v1/stores/(?P<store>[\w-]{1,40})/"
    r"(?:(?P<selling>selling)|reviews/(?P<reviews>[a-z0-9-]{1,120})|products(?:/(?P<slug>[a-z0-9-]{1,120}))?|images/(?P<image>[0-9a-f-]{36}))"
)
JSON = "application/json"
Answer = tuple[int, str, bytes]  # status, type, content
MISSING: Answer = (404, JSON, b"{}")


async def read_catalog(store: StoreData, public_id: str, method: Any, path: Any) -> Answer:
    """Answers one request from the sandbox. Both the method and the path are untrusted."""
    wanted = ADDRESS.fullmatch(path) if isinstance(path, str) else None
    if method != "GET" or wanted is None or wanted["store"] != public_id:
        return MISSING
    try:
        if wanted["image"]:
            return 200, "image/webp", (await find_public_image(store, wanted["image"]))["data"]
        if wanted["selling"]:
            selling = await public_selling(store)
            return (200, JSON, selling.model_dump_json().encode()) if selling else MISSING
        if wanted["reviews"]:
            _, reviews = await reviews_at(store, wanted["reviews"])
            return 200, JSON, TypeAdapter(list[PublicReview]).dump_json(reviews)
        if wanted["slug"]:
            product = await find_product(store, wanted["slug"])
            return 200, JSON, product.model_dump_json().encode()
        products = await public_products(store)
        return 200, JSON, TypeAdapter(list[PublicProduct]).dump_json(products)
    except AppError as problem:
        return problem.status, JSON, json.dumps({}).encode()
