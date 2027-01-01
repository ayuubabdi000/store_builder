"""Own photos on any product, in every store (012, FR-1111, FR-1112, FR-1114)."""

import io
from typing import Any
from uuid import UUID, uuid4

import pytest
from PIL import Image, ImageDraw

from store_builder.commerce.storefront_routes import find_product, public_products
from store_builder.core.database import StoreData
from store_builder.models_gateway.stand_in import StandInModel
from store_builder.own import photos
from tests.integration.test_images import code, make, spot
from tests.integration.test_provisioning import own_store
from tests.integration.test_storefront_api import approve
from tests.shop import Shop


def photo(
    number: int = 0, kind: str = "JPEG", size: tuple[int, int] = (900, 1600), **more: Any
) -> bytes:
    """A tall photo of an invented dress. Each number gives another one."""
    picture = Image.new("RGB", size, (200, number * 25, 60))
    ImageDraw.Draw(picture).rectangle((0, 0, size[0], size[1] // 10), fill="blue")
    out = io.BytesIO()
    picture.save(out, kind, **more)
    return out.getvalue()


def send(shop: Shop, product: dict, data: bytes, number: UUID | None = None, by: Any = None) -> Any:
    address = f"{shop.path}/products/{product['id']}/photos?id={number or uuid4()}"
    return (by or shop.client).post(address, content=data)


@pytest.fixture
def product(shop: Shop) -> dict:
    found: dict = shop.make_products()["products"][0]
    return found


@pytest.fixture
def allowed(shop: Shop, product: dict) -> dict:
    assert shop.post("own/photos-allowed").status_code == 204
    return product


def stored(shop: Shop, image_id: str) -> Image.Image:
    data = shop.client.get(f"{shop.path}/images/{image_id}/file").content
    return Image.open(io.BytesIO(data))


def test_the_owner_says_first_that_they_may(shop: Shop, product: dict) -> None:
    assert shop.client.get(f"{shop.path}/images").json()["photos_allowed"] is False
    refused = send(shop, product, photo())
    assert (refused.status_code, code(refused)) == (409, "photos_not_allowed")
    assert not shop.records("store_images")
    for _ in range(2):  # the first day is kept
        assert shop.post("own/photos-allowed").status_code == 204
    assert shop.client.get(f"{shop.path}/images").json()["photos_allowed"] is True
    assert send(shop, product, photo()).status_code == 201


def test_a_real_photo_comes_before_a_made_picture(shop: Shop, allowed: dict) -> None:
    made = make(shop, "product", allowed["id"])
    shop.post(f"images/{made['id']}/keep")
    first = send(shop, allowed, photo(1)).json()
    second = send(shop, allowed, photo(2)).json()
    assert (first["first"], second["first"]) == (True, False)
    here = spot(shop, "product", allowed["id"])
    assert here["current"]["id"] == first["id"] and here["current"]["own"]
    assert here["more"] == [second["id"]]
    assert {one["id"]: one["own"] for one in here["earlier"]} == {
        made["id"]: False,
        second["id"]: True,
    }
    assert shop.catalog()["products"][0]["image_id"] == first["id"]
    # Nothing is missing here any more.
    shop.post("images/missing")
    shop.work(StandInModel())
    assert spot(shop, "product", allowed["id"])["draft"] is None


def test_nothing_is_cut_off_and_nothing_hidden_stays(shop: Shop, allowed: dict) -> None:
    exif = Image.Exif()
    exif[0x010F] = "SECRET-CAMERA"
    exif[0x0112] = 6  # taken with the phone on its side
    exif.get_ifd(0x8825)[1] = "N"
    sent = photo(size=(1600, 900), exif=exif)
    assert b"SECRET-CAMERA" in sent
    image = send(shop, allowed, sent).json()["id"]
    [record] = shop.records("store_images", {"_id": UUID(image)})
    assert b"SECRET" not in record["data"] and b"EXIF" not in record["data"]
    kept = stored(shop, image)
    assert kept.size == (1024, 1024) and not kept.getexif()
    # Turned upright it is tall, so white is on the left and right, and the blue edge is on a side.
    pixels = kept.convert("RGB")
    assert pixels.getpixel((20, 500)) == (255, 255, 255)
    red, _, _ = pixels.getpixel((450, 500))  # type: ignore[misc]
    assert red > 150


@pytest.mark.parametrize(
    ("data", "says"),
    [
        (b"", "Choose a photo first."),
        (b"<svg onload=alert(1)>", "not a JPEG, PNG, or WebP"),
        (photo()[:900], "damaged"),
        (photo(size=(60, 400)), "too small"),
        (photo(kind="GIF"), "not a JPEG, PNG, or WebP"),
        (b"\xff\xd8" + b"0" * (10 * 1024 * 1024), "larger than 10 MB"),
    ],
)
def test_a_bad_photo_is_named_and_stops_no_other(
    shop: Shop, allowed: dict, data: bytes, says: str
) -> None:
    refused = send(shop, allowed, data)
    assert (refused.status_code, code(refused)) == (422, "photo_unusable")
    assert says in refused.json()["error"]["message"]
    assert send(shop, allowed, photo()).status_code == 201


def test_sending_again_never_adds_twice(shop: Shop, allowed: dict) -> None:
    number = uuid4()
    for _ in range(2):  # the first answer got lost
        assert send(shop, allowed, photo(), number).json() == {"id": str(number), "first": True}
    again = send(shop, allowed, photo())  # the same photo, chosen once more
    assert (again.status_code, code(again)) == (409, "photo_there_already")
    assert len(shop.records("store_images", {"own": True})) == 1
    shop.post(f"images/{number}/discard")
    assert send(shop, allowed, photo()).status_code == 201  # it was deleted, so it may come back


def test_a_product_has_as_many_photos_as_its_owner_wants(shop: Shop, allowed: dict) -> None:
    for number in range(9):
        assert send(shop, allowed, photo(number)).status_code == 201
    more = spot(shop, "product", allowed["id"])["more"]
    assert len(more) == 8
    same = {"pictures": more[::-1]}
    assert shop.client.put(f"{shop.path}/images/more/{allowed['id']}", json=same).status_code == 200
    # Its own page shows all of them, and a list of many products stays small.
    approve(shop)
    store = StoreData(shop.db, own_store(shop)["_id"])
    [listed] = [one for one in shop.call(public_products, store) if str(one.id) == allowed["id"]]
    whole = shop.call(find_product, store, listed.slug)
    assert (len(listed.pictures), len(whole.pictures)) == (4, 8)
    assert [one.ref for one in whole.pictures] == more[::-1]


def test_the_limits_of_a_store(shop: Shop, allowed: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(photos, "MOST_A_DAY", 2)
    assert send(shop, allowed, photo(1)).status_code == 201
    left = shop.client.get(f"{shop.path}/images").json()["left"]
    assert left == 999
    monkeypatch.setattr("store_builder.images.storage.MOST", 1)
    assert code(send(shop, allowed, photo(2))) == "too_many_images"
    monkeypatch.setattr("store_builder.images.storage.MOST", 1_000)
    assert send(shop, allowed, photo(2)).status_code == 201
    assert code(send(shop, allowed, photo(3))) == "uploads_used_up"


def test_the_original_stays_when_the_ai_changes_it(shop: Shop, allowed: dict) -> None:
    mine = send(shop, allowed, photo()).json()["id"]
    before = stored(shop, mine).tobytes()
    shop.post(f"images/{mine}/change", {"request": "Lighter background"})
    assert shop.work(StandInModel())["status"] == "succeeded"
    draft = spot(shop, "product", allowed["id"])["draft"]
    assert draft["own"] is False
    shop.post(f"images/{draft['id']}/keep")
    earlier = spot(shop, "product", allowed["id"])["earlier"]
    assert [one["id"] for one in earlier] == [mine] and earlier[0]["own"]
    assert stored(shop, mine).tobytes() == before


def test_a_number_from_a_table_finds_its_product(shop: Shop, allowed: dict) -> None:
    file = b"number,name,price\nC-77,Table candle,12.50\n"
    address = f"{shop.path}/products/table"
    seen = shop.client.post(f"{address}/look", content=file).json()
    saved = shop.client.post(address, params={"mark": seen["mark"], "known": "leave"}, content=file)
    assert saved.status_code == 200, saved.text
    numbers = {one["name"]: one["number"] for one in shop.catalog()["products"]}
    assert numbers["Table candle"] == "C-77" and numbers[allowed["name"]] is None
