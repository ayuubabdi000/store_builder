"""Shoppers get photos in the size of their screen, also in older stores (006, FR-505, FR-506)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from store_builder.images import sizes
from store_builder.images.files import to_webp
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.real import show_version
from tests.security.test_store_isolation import EXAMPLES
from tests.shop import Shop


def photo(width: int = 1024, height: int = 1024) -> bytes:
    """With so many edges that a smaller one needs much less room."""
    picture = Image.effect_noise((width, height), 60).convert("RGB")
    ImageDraw.Draw(picture).ellipse((50, 50, width // 2, height // 2), fill="#1f5c4a")
    return to_webp(picture)


def add(shop: Shop, data: bytes, product: str | None = None, **more: Any) -> str:
    [store_id] = {one["_id"] for one in shop.records("stores")}
    image_id = uuid4()
    about = {"kind": "product" if product else "hero", "status": "kept", "data": data, **more}
    record = {
        **EXAMPLES["store_images"],
        "_id": image_id,
        "store_id": store_id,
        "product_id": UUID(product) if product else None,
        **about,
    }

    async def save() -> None:
        await shop.db["store_images"].insert_one(record)

    shop.call(save)
    return str(image_id)


def width_of(answer: Any) -> int:
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "image/webp"
    return Image.open(io.BytesIO(answer.content)).width


@pytest.fixture
def online(shop: Shop, products: list[dict]) -> Shop:
    show_version(shop, real=False)
    return shop


def test_owners_get_sizes_too(shop: Shop, products: list[dict]) -> None:
    original = photo()
    image = add(shop, original, products[0]["id"])
    draft = add(shop, original, products[0]["id"], status="draft")

    def get(which: str, wish: str = "") -> Any:
        return shop.client.get(f"{shop.path}/images/{which}/file{wish}")

    for which in (image, draft):
        assert get(which).content == original
        assert [width_of(get(which, f"?w={one}")) for one in (160, 400, 400)] == [160, 400, 400]
        assert get(which, "?w=160").headers["cache-control"] == "no-store"
        for wrong in ("?w=161", "?w=", "?w=full"):
            assert get(which, wrong).status_code == 404, wrong
    # Most drafts are thrown away, so nothing is kept for them.
    kept = shop.records("image_sizes")
    assert sorted((str(one["image_id"]), one["width"]) for one in kept) == [
        (image, 160),
        (image, 400),
    ]


def test_each_size(online: Shop, shopper: Shopper, products: list[dict]) -> None:
    original = photo()
    image = add(online, original, products[0]["id"])

    def get(wish: str = "") -> Any:
        return shopper.client.get(f"/images/{image}{wish}")

    assert [width_of(get(f"?w={one}")) for one in (160, 400, 800)] == [160, 400, 800]
    small, middle, full = get("?w=160"), get("?w=400"), get("?w=full")
    assert len(small.content) < len(middle.content) < len(full.content)
    assert full.content == original
    # Never larger than it was.
    assert width_of(get("?w=1200")) == 1024 and len(get("?w=1200").content) <= len(original)
    # A store from before says no size, and gets a smaller one without being published again.
    assert width_of(get()) == 800 and len(get().content) < len(original)
    assert "max-age=86400" in get().headers["cache-control"]
    assert get().headers["x-content-type-options"] == "nosniff"
    for wrong in ("?w=161", "?w=", "?w=../x", "?w=99999"):
        assert get(wrong).status_code == 404, wrong
    kept = online.records("image_sizes")
    assert sorted(one["width"] for one in kept) == [160, 400, 800, 1200]


def test_wide_pictures_of_a_store(online: Shop, shopper: Shopper) -> None:
    image = add(online, photo(1536, 656))
    assert width_of(shopper.client.get(f"/images/{image}")) == 1200
    wide = Image.open(io.BytesIO(shopper.client.get(f"/images/{image}?w=400").content))
    assert wide.size == (400, 171)  # nothing is cut off


def test_a_simple_picture_does_not_grow(
    online: Shop, shopper: Shopper, products: list[dict]
) -> None:
    out = io.BytesIO()
    Image.new("RGB", (300, 300), "#1f5c4a").save(out, "WEBP", quality=1)
    image = add(online, out.getvalue(), products[0]["id"])
    answer = shopper.client.get(f"/images/{image}?w=800")
    assert width_of(answer) == 300 and len(answer.content) <= len(out.getvalue())


def test_many_first_visits_at_once(
    online: Shop, shopper: Shopper, products: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    image = add(online, photo(), products[0]["id"])
    with ThreadPoolExecutor(8) as visitors:
        answers = list(
            visitors.map(lambda _: shopper.client.get(f"/images/{image}?w=400"), range(8))
        )
    assert {one.status_code for one in answers} == {200}
    assert len({one.content for one in answers}) == 1
    assert len(online.records("image_sizes")) == 1

    # Later visits only read it.
    def never(*_: Any) -> bytes:
        raise AssertionError("it was made again")

    monkeypatch.setattr(sizes, "_shrink", never)
    assert shopper.client.get(f"/images/{image}?w=400").status_code == 200


def test_only_what_shoppers_may_see(
    online: Shop, shopper: Shopper, gateway: TestClient, products: list[dict]
) -> None:
    image = add(online, photo(), products[0]["id"])
    draft = add(online, photo(), products[0]["id"], status="draft")
    address = f"/images/{image}?w=400"
    assert shopper.client.get(address).status_code == 200
    for unknown in (draft, str(uuid4())):
        for wish in ("", "?w=400", "?w=full"):
            assert shopper.client.get(f"/images/{unknown}{wish}").status_code == 404

    async def of_somebody_else() -> None:
        record = await online.db["store_images"].find_one({"_id": UUID(image)})
        await online.db["store_images"].insert_one(
            {**record, "_id": foreign, "store_id": uuid4(), "product_id": None}
        )

    foreign = uuid4()
    online.call(of_somebody_else)
    assert shopper.client.get(f"/images/{foreign}?w=400").status_code == 404
    assert Shopper(gateway, "wax").client.get(address).status_code == 404

    # A product that is not sold any more takes its picture along, also the kept sizes.
    async def change(collection: str, fields: dict[str, Any]) -> None:
        await online.db[collection].update_many({}, {"$set": fields})

    online.call(change, "products", {"status": "archived"})
    assert shopper.client.get(address).status_code == 404
    online.call(change, "products", {"status": "approved"})
    assert shopper.client.get(address).status_code == 200
    online.call(change, "stores", {"closed_for": ["owner"]})
    closed = shopper.client.get(address)
    assert closed.status_code == 404 and "This store is closed" in closed.text


def test_a_deleted_picture_leaves_no_small_one(
    online: Shop, shopper: Shopper, products: list[dict]
) -> None:
    image = add(online, photo(), products[0]["id"])
    other = add(online, photo(), products[1]["id"])
    for one in (image, other):
        assert shopper.client.get(f"/images/{one}?w=160").status_code == 200
    assert online.post(f"images/{image}/discard").status_code == 200
    assert [str(one["image_id"]) for one in online.records("image_sizes")] == [other]
    assert shopper.client.get(f"/images/{image}?w=160").status_code == 404
