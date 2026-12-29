"""What an owner has said once is filled in everywhere else, and nothing is made up (009, US2)."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import ORIGIN
from tests.integration.test_accounts import browser
from tests.integration.test_helpers import join
from tests.shop import API, CONTACT, Shop

PASSWORD = "a long test password"
EVC = {"kind": "mobile", "service": "EVC Plus", "number": "061 234 5678", "name": "Asha Ali",
       "on": True}  # fmt: skip
NOTHING = {"number": None, "receiver": None, "area": None, "returns": None}


@pytest.fixture
def fresh(shop: Shop) -> Shop:
    """A store of which nothing is known but its business idea."""

    async def forget() -> None:
        await shop.db["stores"].update_many({}, {"$unset": {"contact": 1}})

    shop.call(forget)
    return shop


def selling(shop: Shop, path: str = "") -> dict:
    answer = shop.client.get(f"{path or shop.path}/selling")
    assert answer.status_code == 200, answer.text
    return answer.json()


def contact(shop: Shop, path: str = "") -> dict:
    return shop.client.get(f"{path or shop.path}/contact").json()


def pay(shop: Shop, *methods: dict[str, Any], path: str = "") -> None:
    at = path or shop.path
    body = {"methods": methods, "password": PASSWORD, "revision": selling(shop, at)["revision"]}
    saved = shop.client.put(f"{at}/selling/methods", json=body)
    assert saved.status_code == 200, saved.text


def deliver(shop: Shop, **more: Any) -> None:
    body = {"areas": [], "collect": {"on": False}, "returns": "", "return_days": 14,
            "pay_hours": 48, "revision": selling(shop)["revision"], **more}  # fmt: skip
    saved = shop.client.put(f"{shop.path}/selling", json=body)
    assert saved.status_code == 200, saved.text


def second_store(shop: Shop) -> str:
    made = shop.client.post(f"{API}/workspaces", json={})
    assert made.status_code == 201
    return f"{API}/workspaces/{made.json()['id']}"


def test_nothing_is_known_and_nothing_is_made_up(fresh: Shop) -> None:
    """Above all no number, and no name of a person."""
    assert selling(fresh)["suggested"] == NOTHING
    assert contact(fresh)["suggested"] == {"name": "", "email": "owner@example.com", "phone": ""}


def test_the_phone_of_the_contact_can_receive_money(fresh: Shop) -> None:
    about = {**CONTACT, "phone": "+252 61 2345678"}
    assert fresh.client.put(f"{fresh.path}/contact", json=about).status_code == 200
    found = selling(fresh)
    assert found["suggested"]["number"] == "+252612345678"
    # The name of a business is not the name of whoever receives the money.
    assert found["suggested"]["receiver"] is None
    # Reading saves nothing.
    assert found["methods"] == [] and found["revision"] == 0
    assert fresh.records("selling") == []


def test_the_receiver_is_typed_once(fresh: Shop) -> None:
    pay(fresh, EVC)
    assert selling(fresh)["suggested"]["receiver"] == "Asha Ali"
    pay(fresh, {**EVC, "on": False}, {"kind": "cash", "on": True})
    assert selling(fresh)["suggested"]["receiver"] == "Asha Ali"


def test_the_first_delivery_area(shop: Shop) -> None:
    shop.make_products()
    area = selling(shop)["suggested"]["area"]
    summary = shop.summary()
    assert summary and area == summary["commerce"]["delivery_area"]
    deliver(shop, areas=[{"name": "Hodan", "price_minor": 100}])
    assert selling(shop)["suggested"]["area"] is None  # the owner has said it


def test_an_area_that_is_too_long(shop: Shop) -> None:
    """The plan can hold a whole sentence. It is no name of an area."""
    shop.make_products()

    async def longer() -> None:
        change = {"$set": {"summary.commerce.delivery_area": "x" * 61}}
        await shop.db["briefs"].update_many({}, change)

    shop.call(longer)
    assert selling(shop)["suggested"]["area"] is None


def test_the_contact_begins_with_the_brand(fresh: Shop) -> None:
    fresh.make_products()
    assert contact(fresh)["suggested"]["name"] == fresh.brand()["name"]
    assert contact(fresh)["contact"] is None  # it is only a suggestion


NUMBERS = [("+252 61 2345678", "+252612345678"), ("061 234 5678", ""), ("Merchant 77", "")]


@pytest.mark.parametrize(("number", "phone"), NUMBERS)
def test_the_number_for_money_as_a_phone(fresh: Shop, number: str, phone: str) -> None:
    """Only if it is a whole phone number. The country is never guessed."""
    pay(fresh, {**EVC, "number": number})
    assert contact(fresh)["suggested"]["phone"] == phone


def test_a_bank_account_is_no_phone(fresh: Shop) -> None:
    bank = {**EVC, "kind": "bank", "service": "Example Bank", "number": "+252 61 7654321"}
    pay(fresh, bank)
    assert selling(fresh)["suggested"]["number"] is None
    assert contact(fresh)["suggested"]["phone"] == ""
    assert selling(fresh)["suggested"]["receiver"] == "Asha Ali"


def test_a_second_store_of_the_same_owner(fresh: Shop) -> None:
    about = {**CONTACT, "phone": "+252 61 2345678"}
    fresh.client.put(f"{fresh.path}/contact", json=about)
    pay(fresh, EVC)
    deliver(fresh, returns="Bring it back unused, with its box.")
    second = second_store(fresh)
    assert selling(fresh, second)["suggested"] == {
        "number": "061 234 5678",  # what received money before, and not only a phone
        "receiver": "Asha Ali",
        "area": None,
        "returns": "Bring it back unused, with its box.",
    }
    found = contact(fresh, second)["suggested"]
    assert (found["phone"], found["email"]) == ("+252612345678", CONTACT["email"])
    assert found["name"] == ""  # another store can be another business
    assert selling(fresh, second)["methods"] == []


def test_the_second_store_begins_in_the_same_country(fresh: Shop) -> None:
    idea = {"description": "I sell handmade bags in Nairobi.", "country": "Kenya",
            "currency": "KES"}  # fmt: skip
    assert fresh.client.put(f"{fresh.path}/brief", json=idea).status_code == 200
    brief = fresh.client.get(f"{second_store(fresh)}/brief").json()
    assert (brief["country"], brief["currency"], brief["description"]) == ("Kenya", "KES", "")


def test_what_the_owner_changed_stays(fresh: Shop) -> None:
    pay(fresh, EVC)
    second = second_store(fresh)
    pay(fresh, {**EVC, "name": "Hodan Nur", "number": "0907 111 222"}, path=second)
    found = selling(fresh, second)
    assert found["methods"][0]["name"] == found["suggested"]["receiver"] == "Hodan Nur"
    assert selling(fresh)["methods"][0]["name"] == "Asha Ali"


def test_nothing_of_anybody_else(
    app: FastAPI, client: TestClient, checkpoints: Any, fresh: Shop
) -> None:
    fresh.client.put(f"{fresh.path}/contact", json={**CONTACT, "phone": "+252 61 2345678"})
    pay(fresh, EVC)
    visitor = TestClient(app, headers={"Origin": ORIGIN})
    visitor.portal = client.portal
    other = Shop(app, visitor, checkpoints, "other@example.com")

    async def forget() -> None:
        mine = {"contact.email": CONTACT["email"], "contact.phone": ""}
        await other.db["stores"].update_many(mine, {"$unset": {"contact": 1}})

    other.call(forget)
    assert selling(other)["suggested"] == NOTHING
    assert contact(other)["suggested"]["phone"] == ""


def test_helpers_learn_nothing(app: FastAPI, fresh: Shop) -> None:
    pay(fresh, EVC)
    helper = join(app, fresh, products=True)
    for page in ("selling", "contact"):
        assert helper.get(f"{fresh.path}/{page}").status_code == 403
    assert browser(app, fresh.client).get(f"{fresh.path}/selling").status_code == 401
