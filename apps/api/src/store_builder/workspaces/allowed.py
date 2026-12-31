"""What helpers of a store may do (006, FR-522, FR-523).

**Everything that is not in this list is only for the owner.** So a new address that somebody
forgets here is closed for helpers, and never open by accident. `test_helpers.py` goes through all
addresses of the program and compares them with this list.
"""

from collections.abc import Mapping
from typing import Literal

Part = Literal["orders", "products"]
BOTH: frozenset[Part] = frozenset({"orders", "products"})
ORDERS: frozenset[Part] = frozenset({"orders"})
PRODUCTS: frozenset[Part] = frozenset({"products"})

# Method and address after "/workspaces/{workspace_id}".
ALLOWED: Mapping[str, frozenset[Part]] = {
    # The name of the store, and the marks in the menu
    "GET ": BOTH,
    "GET /steps": BOTH,
    # Which emails they get themselves
    "GET /emails": BOTH,
    "PUT /emails": BOTH,
    # Orders, requests for help, and who ordered
    "GET /overview": ORDERS,
    "GET /orders": ORDERS,
    "POST /orders/search": ORDERS,
    "GET /orders/{number}": ORDERS,
    "GET /orders/{number}/photos/{photo_id}": ORDERS,
    "POST /orders/{number}/state": ORDERS,
    "POST /orders/{number}/step": ORDERS,
    "POST /orders/{number}/returned": ORDERS,
    "POST /orders/{number}/requests/{request_id}": ORDERS,
    "POST /orders/{number}/link": ORDERS,
    "GET /customers": ORDERS,
    "GET /customers/{number}": ORDERS,
    "GET /receipts": ORDERS,
    "GET /product-reviews": ORDERS,
    "PUT /product-reviews/{review_id}/reply": ORDERS,
    "POST /product-reviews/{review_id}/report": ORDERS,
    "POST /receipts/download": ORDERS,
    # Products and stock
    "GET /products": PRODUCTS,
    "POST /products": PRODUCTS,
    "POST /products/sizes": PRODUCTS,
    "PATCH /products/{product_id}": PRODUCTS,
    "DELETE /products/{product_id}": PRODUCTS,
    "POST /products/{product_id}/photo-rights": PRODUCTS,
    "POST /products/{product_id}/photos": PRODUCTS,
    "GET /photo-drafts": PRODUCTS,
    "POST /photo-drafts": PRODUCTS,
    "PATCH /photo-drafts/{draft_id}": PRODUCTS,
    "DELETE /photo-drafts/{draft_id}": PRODUCTS,
    "POST /photo-drafts/{draft_id}/split": PRODUCTS,
    "POST /photo-drafts/price": PRODUCTS,
    "POST /photo-drafts/join": PRODUCTS,
    "POST /photo-drafts/finish": PRODUCTS,
    "POST /catalog/approve": PRODUCTS,
    "GET /products/table": PRODUCTS,
    "POST /products/table/look": PRODUCTS,
    "POST /products/table": PRODUCTS,
    "GET /stock": PRODUCTS,
    "PUT /stock": PRODUCTS,
    "GET /reviews": PRODUCTS,
    # What work costs. How much the owner has left is not in it.
    "GET /prices": PRODUCTS,
    # The state of work on products, which the page shows
    "GET /jobs": PRODUCTS,
    "GET /jobs/{job_id}": PRODUCTS,
    # Pictures of products. The big ones of the store are refused in images/routes.py.
    "GET /store": PRODUCTS,
    "GET /images": PRODUCTS,
    "POST /images": PRODUCTS,
    "PUT /images/more/{product_id}": PRODUCTS,
    "POST /images/{image_id}/change": PRODUCTS,
    "POST /images/{image_id}/keep": PRODUCTS,
    "POST /images/{image_id}/discard": PRODUCTS,
    "GET /images/{image_id}/file": PRODUCTS,
}


def may(parts: frozenset[Part], method: str, path: str) -> bool:
    """`path` is the pattern of the address, with the names of its parts."""
    after = path.partition("/workspaces/{workspace_id}")[2]
    return bool(parts & ALLOWED.get(f"{method} {after}", frozenset()))
