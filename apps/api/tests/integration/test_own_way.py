"""An owner who sells already: the business and the logo, without any AI (012)."""

import io
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from PIL import Image

from store_builder.models_gateway.stand_in import StandInModel
from tests.integration.test_accounts import browser
from tests.integration.test_images import code
from tests.integration.test_own_photos import photo
from tests.integration.test_provisioning import approve
from tests.shop import API, Shop
from tests.unit.test_logo_colors import logo

BUSINESS = {
    "name": "Hodan Fashion",
    "what": "Dresses, hijabs, and bags",
    "phone": "+252 61 2345678",
    "color": "#ffd700",
}


def png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


class Own:
    """A store of somebody who sells already."""

    def __init__(self, shop: Shop) -> None:
        made = shop.client.post(f"{API}/workspaces", json={"way": "own"}).json()
        self.client, self.shop, self.made = shop.client, shop, made
        self.path = f"{API}/workspaces/{made['id']}"

    def read(self, part: str = "own") -> Any:
        return self.client.get(f"{self.path}/{part}").json()

    def save(self, **changes: Any) -> Any:
        return self.client.put(f"{self.path}/own/business", json={**BUSINESS, **changes})

    def send_logo(self, picture: Image.Image) -> Any:
        return self.client.put(f"{self.path}/logo", content=png(picture))


@pytest.fixture
def own(shop: Shop) -> Own:
    return Own(shop)


def test_a_store_knows_its_way(shop: Shop, own: Own) -> None:
    assert own.made["way"] == "own"
    ways = {one["id"]: one["way"] for one in shop.client.get(f"{API}/workspaces").json()}
    assert ways[own.made["id"]] == "own" and list(ways.values()).count("idea") == 1
    seen = own.read()
    assert (seen["way"], seen["next"]) == ("own", "business")
    # As in the store that this owner has already.
    assert (seen["business"]["country"], seen["business"]["currency"]) == ("Somalia", "KES")


def test_the_business_becomes_a_brand_without_ai(shop: Shop, own: Own) -> None:
    saved = own.save()
    assert saved.status_code == 200, saved.text
    view = saved.json()
    assert view["next"] == "products"
    assert view["business"]["phone"] == "+252612345678" and view["business"]["whatsapp"]
    assert view["business"]["color"] != "#ffd700"  # too light for words, so it is darker
    brand = own.read("brand")
    assert brand["approved"] and not brand["is_example"]
    assert (brand["name"], brand["tagline"]) == (BUSINESS["name"], BUSINESS["what"])
    assert own.read("contact")["contact"]["name"] == BUSINESS["name"]
    assert own.read("brief")["description"] == BUSINESS["what"]  # one place for each detail
    names = {one["name"] for one in shop.client.get(f"{API}/workspaces").json()}
    assert BUSINESS["name"] in names
    assert not shop.records("jobs", {"kind": {"$exists": True}})  # nobody was asked


def test_saving_again_changes_only_what_is_new(shop: Shop, own: Own) -> None:
    own.save()
    before = own.read("brand")
    assert own.save(color=before["colors"]["primary"]).status_code == 200
    assert own.read("brand")["revision"] == before["revision"]
    edit = {k: before[k] for k in ("name", "description", "voice", "colors", "font", "revision")}
    client = shop.client
    edited = client.put(f"{own.path}/brand", json={**edit, "tagline": "Made to be worn"})
    assert edited.status_code == 200
    assert own.save(name="Hodan", color=None).status_code == 200
    after = own.read("brand")
    assert (after["name"], after["tagline"]) == ("Hodan", "Made to be worn")
    assert after["approved"] and after["colors"] == before["colors"]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": "x"}, "name"),
        ({"what": ""}, "what"),
        ({"phone": "061 2345678"}, "phone"),
        ({"phone": ""}, "phone"),
        ({"color": "gold"}, "color"),
        ({"currency": "SOS"}, "currency"),
    ],
)
def test_each_wrong_field_is_named(own: Own, changes: dict, field: str) -> None:
    refused = own.save(**changes)
    assert refused.status_code == 422 and list(refused.json()["error"]["fields"]) == [field]
    assert own.read("brand") is None


def test_forbidden_goods_stop_before_anything_is_saved(own: Own) -> None:
    refused = own.save(what="Cocaine")
    assert code(refused) == "forbidden"
    assert own.read("brand") is None and own.read("brief")["description"] == ""


def test_only_for_stores_that_began_this_way(shop: Shop) -> None:
    refused = shop.client.put(f"{shop.path}/own/business", json=BUSINESS)
    assert (refused.status_code, code(refused)) == (409, "other_way")
    assert shop.client.get(f"{shop.path}/own").json()["way"] == "idea"


def test_a_logo_keeps_its_shape_and_suggests_colors(own: Own) -> None:
    assert code(own.send_logo(logo("#0b5fa5"))) == "photos_not_allowed"
    own.client.post(f"{own.path}/own/photos-allowed")
    seen = own.send_logo(logo("#0b5fa5")).json()
    assert seen["colors"] == ["#0b5fa5"]
    assert seen["width"] / seen["height"] == pytest.approx(161 / 121, rel=0.02)  # no empty edge
    data = own.client.get(f"{own.path}/images/{seen['id']}/file").content
    with Image.open(io.BytesIO(data)) as kept:
        assert kept.size == (seen["width"], seen["height"])
    assert own.read()["logo"] == seen
    own.save()
    pdf = own.client.post(f"{own.path}/brand/pdf").content
    assert pdf.startswith(b"%PDF") and b"/Subtype /Image" in pdf
    wide = Image.new("RGBA", (3000, 150), "#a33030")
    assert own.send_logo(wide).json()["width"] == 800
    assert len(own.shop.records("store_images", {"kind": "logo", "status": "kept"})) == 1
    assert own.client.delete(f"{own.path}/logo").status_code in (200, 204)
    assert own.read("logo") is None


@pytest.mark.parametrize("picture", [Image.new("RGBA", (300, 100)), Image.new("RGB", (300, 20))])
def test_an_empty_or_tiny_logo_is_refused(own: Own, picture: Image.Image) -> None:
    own.client.post(f"{own.path}/own/photos-allowed")
    assert code(own.send_logo(picture)) == "photo_unusable"


def test_a_logo_is_not_one_of_the_pictures(own: Own) -> None:
    own.client.post(f"{own.path}/own/photos-allowed")
    number = own.send_logo(logo("#0b5fa5")).json()["id"]
    for call, body in (("keep", None), ("discard", None), ("change", {"request": "Bigger"})):
        answer = own.client.post(f"{own.path}/images/{number}/{call}", json=body)
        assert answer.status_code == 404
    assert {one["kind"] for one in own.read("images")["places"]} == {"brand", "hero", "banner"}


def test_another_owner_and_a_helper_reach_no_logo(app: FastAPI, own: Own) -> None:
    own.client.post(f"{own.path}/own/photos-allowed")
    own.send_logo(logo("#0b5fa5"))
    person = browser(app, own.client)
    account = {"email": "other@example.com", "password": "a long test password"}
    person.post(f"{API}/auth/register", json=account)
    for part in ("own", "logo"):
        assert person.get(f"{own.path}/{part}").status_code == 404
    assert person.delete(f"{own.path}/logo").status_code == 404


def test_a_store_shows_its_logo_with_the_next_version(shop: Shop) -> None:
    """Also one that began with an idea."""
    shop.make_products()
    approve(shop)
    assert shop.post("jobs", {"kind": "build_store"}).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()

    def settings() -> dict:
        found = shop.records("store_configs")
        newest: dict = max(found, key=lambda one: one["revision"])["settings"]
        return newest

    assert "logo" not in settings()
    before = shop.client.get(f"{shop.path}/store").json()["ai_pictures"]
    shop.post("own/photos-allowed")
    white = shop.client.put(f"{shop.path}/logo", content=png(logo("#ffffff", "#ffffff"))).json()
    store = shop.client.get(f"{shop.path}/store").json()
    assert store["changed"] and store["ai_pictures"] == before
    assert shop.post("jobs", {"kind": "update_store"}).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded", shop.job()
    assert settings()["logo"]["id"] == white["id"] and settings()["logo"]["plate"] is True
    # The version still shows it, so its file stays when another one follows.
    shop.client.put(f"{shop.path}/logo", content=png(logo("#0b5fa5")))
    [old] = shop.records("store_images", {"_id": UUID(white["id"])})
    assert old["status"] == "kept" and not old["current"] and "data" in old


def test_own_photos_are_not_counted_as_made_by_ai(shop: Shop) -> None:
    product = shop.make_products()["products"][0]
    shop.post("own/photos-allowed")
    address = f"{shop.path}/products/{product['id']}/photos?id={UUID(int=7)}"
    assert shop.client.post(address, content=photo()).status_code == 201
    assert shop.client.get(f"{shop.path}/store").json()["ai_pictures"] == 0
