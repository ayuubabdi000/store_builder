"""What each kind of AI work costs an owner, in credits (008, FR-701).

These are the first prices. Nobody pays them before the day that the operator chooses.
"""

from datetime import timedelta

FIRST = {
    "create_store": 15,
    "create_brand": 3,
    "create_products": 12,
    "create_samples": 3,
    "search_products": 10,
    "add_product": 1,
    "create_image": 1,
    "change_image": 1,
    "create_missing_images": 1,
    "build_store": 12,
    "edit_store": 12,
}
NOTICE = timedelta(days=7)  # owners read a higher price so long before it counts
EACH_PICTURE = frozenset({"create_missing_images"})  # the price counts for each of them
# No AI, or only in a rare case. A new kind of work must be here or above, or a test fails.
FREE = frozenset({"update_store", "publish_store", "use_supplier_photo"})
# Uses no AI and puts nothing online, so it is work by hand. All other work needs a running plan.
WITHOUT_PLAN = frozenset({"use_supplier_photo"})


def price_of(kind: str, pictures: int = 1, prices: dict[str, int] = FIRST) -> int:
    """The whole price. Raises KeyError for work that nobody has thought about."""
    if kind in FREE:
        return 0
    return prices[kind] * (pictures if kind in EACH_PICTURE else 1)
