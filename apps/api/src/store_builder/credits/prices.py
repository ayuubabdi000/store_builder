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
    "suggest_from_photos": 1,
}
ONE_PICTURE = "create_missing_images"  # its price also counts for pictures of a new store
NOTICE = timedelta(days=7)  # owners read a higher price so long before it counts
EACH_PICTURE = frozenset({"create_missing_images"})  # the price counts for each of them
WITH_PICTURES = frozenset({"build_store"})  # each picture that it makes costs extra (009, L8)
EACH_FIVE = frozenset({"suggest_from_photos"})  # the price counts for each 5 photos begun (012)
# No AI, or only in a rare case. A new kind of work must be here or above, or a test fails.
FREE = frozenset({"update_store", "make_own_store", "publish_store", "use_supplier_photo"})
# Uses no AI and puts nothing online, so it is work by hand. All other work needs a running plan.
WITHOUT_PLAN = frozenset({"use_supplier_photo", "make_own_store"})


def fives(photos: int) -> int:
    """1 to 5 are one, 6 to 10 are two."""
    return -(-photos // 5)


def price_of(kind: str, pictures: int | None = None, prices: dict[str, int] = FIRST) -> int:
    """The whole price. Raises KeyError for work that nobody has thought about."""
    if kind in FREE:
        return 0
    if kind in EACH_PICTURE:
        return prices[kind] * (1 if pictures is None else pictures)
    if kind in EACH_FIVE:
        return prices[kind] * fives(1 if pictures is None else pictures)
    extra = (pictures or 0) if kind in WITH_PICTURES else 0
    return prices[kind] + extra * prices[ONE_PICTURE]
