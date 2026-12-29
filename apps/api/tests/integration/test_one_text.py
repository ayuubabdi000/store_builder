"""One text about the business is enough for a plan (009, User Story 1)."""

from typing import Any

import pytest

from store_builder.models_gateway.stand_in import StandInModel
from tests.fakes.coding_model import BRAND, FakeModel, category, plan
from tests.shop import API, Shop

ONE = {"description": "I sell handmade bags for women in Mogadishu."}
NO_NAME = plan(name="Hodan Bags", market="Somalia")


def write(shop: Shop, **more: Any) -> None:
    assert shop.client.put(f"{shop.path}/brief", json={**ONE, **more}).status_code == 200
    shop.submit()


def summary(shop: Shop) -> dict:
    found = shop.summary()
    assert found
    return found


def confirm(shop: Shop) -> None:
    body = {"revision": summary(shop)["revision"]}
    assert shop.post("brief/summary/confirm", body).status_code == 200


def corrected(shop: Shop, **changes: Any) -> dict:
    """The owner changes something in the plan, and saves."""
    now = summary(shop)
    identity = {**now["identity"], **changes.pop("identity", {})}
    body = {
        "revision": now["revision"],
        "identity": identity,
        "delivery_area": now["commerce"]["delivery_area"],
        "quantity_limit": now["plan"]["quantity_limit"],
        "categories": now["plan"]["categories"],
        **changes,
    }
    saved = shop.client.put(f"{shop.path}/brief/summary", json=body)
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_only_a_description(shop: Shop) -> None:
    write(shop)
    shop.start()
    model = FakeModel(NO_NAME, BRAND)
    assert shop.work(model)["waiting_for"] == "confirm_business"
    asked = model.data()["brief"]
    assert (asked["description"], asked["category"], asked["target_customers"]) == (
        ONE["description"], "", "",
    )  # fmt: skip
    # Nothing was named, so it is Somalia, with dollars.
    assert (asked["country"], asked["currency"]) == ("Somalia", "USD")
    made = summary(shop)
    assert made["identity"]["customers"] and made["plan"]["categories"]
    assert made["identity"]["name"] == "Hodan Bags" and made["identity"]["given_name"] == ""
    assert made["kept"] == []


@pytest.mark.parametrize("words", ["", "Bags", "x" * 19])
def test_too_short(shop: Shop, words: str) -> None:
    shop.client.put(f"{shop.path}/brief", json={"description": words})
    refused = shop.post("brief/submit")
    assert refused.status_code == 422
    assert list(refused.json()["error"]["fields"]) == ["description"]


def test_another_country_and_currency(shop: Shop) -> None:
    write(shop, country="Kenya", currency="KES")
    assert shop.client.get(f"{shop.path}/brief").json()["country"] == "Kenya"
    shop.start()
    model = FakeModel(plan())
    shop.work(model)
    assert model.data()["brief"]["country"] == "Kenya"
    # The words of the owner count more than the field, and the AI is told so.
    rules = model.requests[0].messages[0]["content"]
    assert "unless the description names another" in rules


def test_a_brief_from_before(shop: Shop) -> None:
    """It has no country, and all of its fields still count."""

    async def older() -> None:
        await shop.db["briefs"].update_many({}, {"$unset": {"country": 1}})

    shop.call(older)
    assert shop.client.get(f"{shop.path}/brief").json()["country"] == "Somalia"
    shop.start()
    model = FakeModel(plan())
    shop.work(model)
    given = model.data()["brief"]
    assert given["category"] == "Candles" and given["business_name"] == "Bee & Co"


def test_no_question_beside_a_plan(shop: Shop) -> None:
    """If the AI can make a plan, it makes one, whatever it would also like to know."""
    write(shop)
    shop.start()
    assert shop.work(FakeModel(plan(questions=["What size?"])))["waiting_for"] == "confirm_business"
    assert summary(shop)["questions"] == []


def test_one_question_when_nothing_can_be_understood(shop: Shop) -> None:
    write(shop, description="I want to sell something nice to people.")
    job = shop.start()["id"]
    unclear = {"questions": ["What do you want to sell?", "Who buys it?", "Where?"]}
    asked = shop.work(FakeModel(unclear))
    assert asked["waiting_for"] == "answer_questions"
    assert asked["questions"] == ["What do you want to sell?"]
    assert shop.post(f"jobs/{job}/answers", {"answers": ["Bags"]}).status_code == 200
    model = FakeModel(NO_NAME)
    assert shop.work(model)["waiting_for"] == "confirm_business"
    assert model.data()["answers"] == [{"question": "What do you want to sell?", "answer": "Bags"}]


# The name


def test_the_suggested_name_becomes_the_brand(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    confirm(shop)
    model = FakeModel(BRAND)
    assert shop.work(model)["status"] == "succeeded"
    assert shop.brand()["name"] == "Hodan Bags"


def test_a_name_that_the_owner_changed_in_the_plan(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    assert corrected(shop, identity={"name": "Xamar Bags"})["kept"] == ["name"]
    confirm(shop)
    shop.work(FakeModel(BRAND))
    assert shop.brand()["name"] == "Xamar Bags"


def test_a_name_that_the_owner_gave_first(shop: Shop) -> None:
    write(shop, business_name="Bee & Co")
    shop.start()
    shop.work(FakeModel(NO_NAME))
    assert summary(shop)["identity"]["name"] == "Bee & Co"
    confirm(shop)
    shop.work(FakeModel(BRAND))
    assert shop.brand()["name"] == "Bee & Co"


def test_a_given_name_can_still_be_changed_in_the_plan(shop: Shop) -> None:
    write(shop, business_name="Bee & Co")
    shop.start()
    shop.work(FakeModel(NO_NAME))
    corrected(shop, identity={"name": "Xamar Bags"})
    confirm(shop)
    shop.work(FakeModel(BRAND))
    assert shop.brand()["name"] == "Xamar Bags"


def test_the_list_of_stores_follows_the_brand(shop: Shop) -> None:
    async def fresh() -> None:
        await shop.db["workspaces"].update_many({}, {"$set": {"name": "New store"}})

    def listed() -> str:
        return shop.client.get(f"{API}/workspaces").json()[0]["name"]

    shop.call(fresh)
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    confirm(shop)
    shop.work(FakeModel(BRAND))
    assert listed() == "Hodan Bags"
    now = shop.brand()
    same = ("tagline", "description", "voice", "colors", "font", "revision")
    body = {**{name: now[name] for name in same}, "name": "Hodan & Co"}
    assert shop.client.put(f"{shop.path}/brand", json=body).status_code == 200
    assert listed() == "Hodan & Co"

    # A name that somebody chose before all this stays.
    async def own() -> None:
        await shop.db["workspaces"].update_many({}, {"$set": {"name": "My first shop"}})

    shop.call(own)
    again = {**body, "name": "Third name", "revision": shop.brand()["revision"]}
    assert shop.client.put(f"{shop.path}/brand", json=again).status_code == 200
    assert listed() == "My first shop"


def test_a_plan_without_a_name(shop: Shop) -> None:
    """From an AI that forgot it, or from before. Then the brand finds one, as it did."""
    write(shop)
    shop.start()
    shop.work(FakeModel(plan()))
    assert summary(shop)["identity"]["name"] == ""
    confirm(shop)
    shop.work(FakeModel(BRAND))
    assert shop.brand()["name"] == BRAND["name"]


def test_a_store_without_a_name_at_first(shop: Shop) -> None:
    made = shop.client.post(f"{API}/workspaces", json={})
    assert made.status_code == 201 and made.json()["name"] == "New store"


# What the owner has changed (FR-806)


def test_a_new_plan_keeps_what_the_owner_has_changed(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    changed = corrected(shop, identity={"customers": "Students"}, delivery_area="Hodan")
    assert changed["kept"] == ["customers", "delivery_area"]
    shop.post(f"jobs/{shop.job()['id']}/cancel")
    shop.start()
    other = plan(customers="Tourists", delivery_area="Everywhere", positioning="New words")
    shop.work(FakeModel(other))
    again = summary(shop)
    assert again["identity"]["customers"] == "Students"
    assert again["commerce"]["delivery_area"] == "Hodan"
    assert again["identity"]["positioning"] == "New words"
    assert again["kept"] == ["customers", "delivery_area"]


def test_products_that_the_owner_has_changed(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    mine = [{**summary(shop)["plan"]["categories"][0], "name": "Leather bags"}]
    assert corrected(shop, categories=mine, quantity_limit=5)["kept"] == [
        "categories", "quantity_limit",
    ]  # fmt: skip
    shop.post(f"jobs/{shop.job()['id']}/cancel")
    shop.start()
    shop.work(FakeModel(plan(categories=category(name="Hats"))))
    again = summary(shop)["plan"]
    assert (again["categories"][0]["name"], again["quantity_limit"]) == ("Leather bags", 5)


def test_a_wish_in_words_may_change_everything(shop: Shop) -> None:
    """The owner asks for it, so nothing is held against it."""
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    now = corrected(shop, identity={"customers": "Students"})
    wish = {"revision": now["revision"], "request": "We sell to tourists"}
    assert shop.post("brief/summary/change", wish).status_code == 202
    shop.work(FakeModel(plan(customers="Tourists")))
    again = summary(shop)
    assert again["identity"]["customers"] == "Tourists" and again["kept"] == []


def test_another_business_begins_anew(shop: Shop) -> None:
    write(shop)
    shop.start()
    shop.work(FakeModel(NO_NAME))
    corrected(shop, identity={"customers": "Students"})
    shop.post(f"jobs/{shop.job()['id']}/cancel")
    write(shop, description="I repair and sell old bicycles in Hargeisa.")
    shop.start()
    shop.work(FakeModel(plan(customers="Riders")))
    assert summary(shop)["identity"]["customers"] == "Riders" and summary(shop)["kept"] == []


# Rules, and the stand-in


def test_forbidden_goods_are_still_looked_at(shop: Shop) -> None:
    words = {"description": "I sell guns and ammunition to everybody who asks."}
    shop.client.put(f"{shop.path}/brief", json=words)
    assert shop.post("brief/submit").status_code == 409


def test_the_stand_in_makes_a_plan_from_one_text(shop: Shop) -> None:
    write(shop)
    shop.start()
    assert shop.work(StandInModel())["waiting_for"] == "confirm_business"
    made = summary(shop)
    assert made["identity"]["market"] == "Somalia" and made["is_example"]
    assert made["identity"]["name"] and made["plan"]["categories"]
