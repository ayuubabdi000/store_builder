"""Photos of what is damaged, and remembered details (006, FR-525, FR-526)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from store_builder.core.database import RetentionData
from store_builder.shopping.uploads import split
from tests.filled import everything
from tests.integration.test_discounts import real
from tests.integration.test_helpers import join
from tests.integration.test_operator import boss, owner, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_receipts import pay, step
from tests.real import agreed, details, order_now, send
from tests.shop import Shop

DETAILS = "__Host-details"


def photo(kind: str = "JPEG", size: tuple[int, int] = (3000, 2000), **more: Any) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "#a33").save(out, kind, **more)
    return out.getvalue()


def with_a_place() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "SECRET-CAMERA"
    exif.get_ifd(0x8825)[1] = "N"
    return photo(exif=exif)


@pytest.fixture
def place(real: Shop, shopper: Shopper, products: list[dict]) -> str:
    """The private page of an order that was delivered."""
    found = order_now(real, shopper, products[0])
    pay(real, 1)
    assert step(real, 1, "delivered").status_code == 200
    return found


def ask(shopper: Shopper, place: str, *photos: bytes, **more: str) -> Any:
    fields = {"do": "help", "reason": "damaged", "item-0": "1", "text": "It is broken.", **more}
    files = [("photos", (f"{n}.jpg", data, "image/jpeg")) for n, data in enumerate(photos)]
    return shopper.client.post(
        place, data=fields, files=files or [("photos", ("", b"", "application/octet-stream"))],
        headers=shopper.headers, follow_redirects=False,
    )  # fmt: skip


def seen(shop: Shop) -> dict:
    [one] = shop.client.get(f"{shop.path}/orders/1").json()["real"]["requests"]
    return one


def test_the_owner_sees_clean_photos(
    app: FastAPI, real: Shop, shopper: Shopper, place: str, owner: Any
) -> None:
    done = ask(shopper, place, with_a_place(), photo("PNG", (300, 200)))
    assert done.status_code == 303, done.text
    ids = seen(real)["photos"]
    assert len(ids) == 2
    path = f"{real.path}/orders/1/photos/{ids[0]}"
    answer = real.client.get(path)
    assert answer.headers["content-type"] == "image/webp"
    assert "no-store" in answer.headers["cache-control"]
    picture = Image.open(io.BytesIO(answer.content))
    assert max(picture.size) <= 1600 and not picture.getexif()
    assert "SECRET-CAMERA" not in real.call(everything, real.db)
    # The page only says how many there are.
    page = shopper.client.get(place).text
    assert "Photos sent: 2" in page and ids[0] not in page
    assert owner.client.get(path).status_code == 404
    assert join(app, real, orders=True).get(path).status_code == 200
    assert join(app, real, "other@example.com", products=True).get(path).status_code == 403


@pytest.mark.parametrize(
    ("photos", "says"),
    [
        ([b"no photo at all"], "is not a photo"),
        ([photo(), b"%PDF-1.7"], "is not a photo"),
        ([photo(size=(200, 200))] * 4, "at most 3 photos"),
    ],
)
def test_wrong_files_change_nothing(
    real: Shop, shopper: Shopper, place: str, photos: list[bytes], says: str
) -> None:
    before = real.records("orders")
    answer = ask(shopper, place, *photos)
    assert answer.status_code == 422 and says in answer.text
    assert "It is broken." in answer.text  # the text is still there
    assert real.records("orders") == before and real.records("request_photos") == []


def test_without_photos_and_too_large(real: Shop, shopper: Shopper, place: str) -> None:
    huge = shopper.client.post(
        place, content=b"x", headers={
            **shopper.headers, "Content-Type": "multipart/form-data; boundary=x",
            "Content-Length": "99999999",
        },
    )  # fmt: skip
    assert huge.status_code == 413
    evil = shopper.client.post(place, data={"do": "help"}, files=[("photos", ("a", b"b", "c"))])
    assert evil.status_code == 403  # from no store at all
    assert ask(shopper, place).status_code == 303
    assert seen(real)["photos"] == []


def test_photos_go_with_the_details(real: Shop, shopper: Shopper, place: str) -> None:
    assert ask(shopper, place, photo()).status_code == 303
    [photo_id] = seen(real)["photos"]

    async def later() -> None:
        old = {"$set": {"details_until": datetime.now(UTC) - timedelta(seconds=1)}}
        await real.db["orders"].update_many({}, old)
        await RetentionData(real.db).forget_shoppers(datetime.now(UTC))

    real.call(later)
    assert real.records("request_photos") == []
    assert real.client.get(f"{real.path}/orders/1/photos/{photo_id}").status_code == 404


def test_reading_a_form() -> None:
    body = (
        b'--B\r\nContent-Disposition: form-data; name="text"\r\n\r\nline one\r\nline two\r\n'
        b'--B\r\nContent-Disposition: form-data; name="photos"; filename="a.jpg"\r\n'
        b"Content-Type: image/jpeg\r\n\r\n\x00\r\n--not the end\r\n--B\r\n"
        b'Content-Disposition: form-data; name="photos"; filename=""\r\n\r\n\r\n--B--\r\n'
    )
    sent = split(body, b"B", 10)
    assert sent.fields == {"text": "line one\r\nline two"}
    assert sent.files == [b"\x00\r\n--not the end"]
    for strange in (b"", b"--B", b"--B--", b"garbage", b"--B\r\nno header"):
        assert split(strange, b"B", 10).files == []


# Remembered details


def buy(shop: Shop, shopper: Shopper, product: dict, **more: str) -> Any:
    shopper.put(product)
    given = {**details(shop), **more}
    checked = send(shopper, "/-/order", {**given, "do": "check"})
    assert ('name="keep"' in checked.text) == ("keep" in more)
    return send(shopper, "/-/order", {**given, "agreed": agreed(checked.text), "do": "order"})


def test_only_after_a_choice(real: Shop, shopper: Shopper, products: list[dict]) -> None:
    shopper.put(products[0])
    form = shopper.client.get("/-/order").text
    assert 'name="keep" value="yes">' in form  # never ticked beforehand
    assert buy(real, shopper, products[0]).status_code == 303
    assert DETAILS not in shopper.client.cookies
    shopper.put(products[0])
    assert "Amina" not in shopper.client.get("/-/order").text


def test_the_next_order_is_filled_in(
    real: Shop, gateway: TestClient, shopper: Shopper, products: list[dict]
) -> None:
    done = buy(real, shopper, products[0], keep="yes")
    cookie = next(c for c in done.headers.get_list("set-cookie") if c.startswith(DETAILS))
    for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/", f"Max-Age={180 * 86400}"):
        assert part in cookie
    shopper.put(products[0])
    form = shopper.client.get("/-/order").text
    for kept in ("Amina Yusuf", "Near the old market", "We filled in what this device remembers"):
        assert kept in form
    assert 'name="keep" value="yes">' in form
    # Another device, and a cookie that somebody has changed, fill in nothing.
    other = Shopper(gateway, "bee")
    other.put(products[0])
    assert "Amina" not in other.client.get("/-/order").text
    value = shopper.client.cookies[DETAILS]
    other.client.cookies.set(DETAILS, value[:-4] + "AAAA", domain="bee.shops.localhost.local")
    assert "Amina" not in other.client.get("/-/order").text
    gone = send(shopper, "/-/order", {"do": "forget-details"})
    assert gone.status_code == 303 and "Max-Age=0" in gone.headers["set-cookie"]
    assert "Amina" not in shopper.client.get("/-/order").text
