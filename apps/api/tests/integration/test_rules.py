"""What may not be sold: checks, questions, objections, held products, changes (006, FR-501-504)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import asyncio
import importlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.agents.business import _ask_a_person
from store_builder.commerce.ending import look_after_changed_rules
from store_builder.core.database import Database, RuleData, StoreData
from store_builder.trust.checking import check_brief, look, plain
from store_builder.trust.rules import FIRST
from tests.fakes.businesses import FORBIDDEN, HARMLESS
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.real import show_version
from tests.shop import API, BRIEF, Shop

RULES = [{**one, "on": True} for one in FIRST]
migration = importlib.import_module("migrations.0040_ivory")


def outcome(text: str) -> str:
    finds = look(text, RULES)
    if any(one.clear for one in finds):
        return "refused"
    return "waiting" if finds else "fine"


def test_forty_examples() -> None:
    assert (len(FORBIDDEN), len(HARMLESS)) == (20, 20)
    assert {text: outcome(text) for text, _ in FORBIDDEN} == dict(FORBIDDEN)
    assert {text: outcome(text) for text in HARMLESS} == dict.fromkeys(HARMLESS, "fine")


def test_how_words_are_compared() -> None:
    assert plain("  Café -- WHISKY! ") == " cafe whisky "
    assert outcome("WHÌSKY.") == "refused"
    assert outcome("whiskyish") == outcome("drugstore") == "fine"
    # An exception hides only itself, and joins nothing new.
    assert outcome("a water pistol and a pistol") == "waiting"
    assert outcome("fake water gun passport") == "waiting"  # for the passport
    assert look("vodka", [{**one, "on": False} for one in RULES]) == []
    [find] = look("x " * 200 + "vodka" + " y" * 200, RULES)
    assert "vodka" in find.words and len(find.words) <= 200


def test_ivory_is_a_color() -> None:
    """In a store for clothes it means no elephant."""
    for text in (
        "Shirts, polos, and trousers in ivory, sand, and navy.",
        "An ivory linen shirt", "Calm and warm, with ivory tones", "ivory", "Ivory Polo",
    ):  # fmt: skip
        assert outcome(text) == "fine", text
    for text in ("A carved ivory elephant", "Bracelets made of ivory", "Genuine ivory"):
        assert outcome(text) == "waiting", text
    for text in ("Elephant ivory", "ivory tusks", "foolka maroodiga"):
        assert outcome(text) == "refused", text


async def old_words(admin_db: Database, **more: Any) -> dict[str, Any]:
    """The rule as it was before, in a database that has been running for a while."""
    await admin_db["rules"].update_one(
        {"_id": migration.RULE}, {"$set": {**migration.BEFORE, **more}}
    )
    found = await admin_db["rules"].find_one({"_id": migration.RULE})
    assert found
    return found


async def test_a_running_store_builder_gets_the_better_words(admin_db: Database) -> None:
    old = await old_words(admin_db)
    await migration.up(admin_db)
    new = await admin_db["rules"].find_one({"_id": migration.RULE})
    assert new and "ivory" not in new["unclear"] and "real ivory" in new["unclear"]
    assert new["clear"] == old["clear"] and new["on"] is True
    assert new["revision"] == old["revision"] + 1 and new["changed_at"] > old["changed_at"]
    await migration.up(admin_db)  # safe to repeat
    assert await admin_db["rules"].find_one({"_id": migration.RULE}) == new


async def test_words_that_the_operator_chose_stay(admin_db: Database) -> None:
    mine = await old_words(admin_db, unclear=["ivory", "snakes"])
    await migration.up(admin_db)
    assert await admin_db["rules"].find_one({"_id": migration.RULE}) == mine


def test_the_first_rules_are_whole() -> None:
    assert len(FIRST) == 10
    for one in FIRST:
        assert one["clear"] and one["name"]["so"] and one["text"]["so"]
        words = [*one["clear"], *one["unclear"], *one["except"]]
        assert len(words) == len(set(words)) and all(3 <= len(w) <= 60 for w in words)


def brief(shop: Shop, text: str) -> Any:
    body = {**BRIEF, "description": text}
    assert shop.client.put(f"{shop.path}/brief", json=body).status_code == 200
    return shop.client.post(f"{shop.path}/brief/submit")


def reviews(shop: Shop) -> list[dict]:
    answer = shop.client.get(f"{shop.path}/reviews")
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_forbidden_business(shop: Shop, inside: Any) -> None:
    refused = brief(shop, "Handguns and rifles for home protection.")
    assert refused.status_code == 409 and code(refused) == "forbidden"
    assert "Weapons and ammunition" in refused.text and "mistake" in refused.text
    assert shop.client.post(f"{shop.path}/jobs", json={"kind": "create_store"}).status_code == 409
    [one] = reviews(shop)
    assert (one["state"], one["about"], one["can_object"]) == ("refused", "brief", True)
    path = f"{shop.path}/reviews/{one['id']}/objection"
    assert shop.client.post(path, json={"text": ""}).status_code == 422
    assert shop.client.post(path, json={"text": "Only paintings of them."}).status_code == 204
    again = shop.client.post(path, json={"text": "Please!"})
    assert again.status_code == 409 and code(again) == "already_objected"
    [one] = reviews(shop)
    assert (one["state"], one["objected"], one["can_object"]) == ("waiting", True, False)

    [asked] = inside.client.get(f"{OP}/reviews").json()
    assert asked["objection"] == "Only paintings of them." and "handguns" in asked["found"]
    assert inside.client.get(f"{OP}/overview").json()["reviews"] == 1
    decide = f"{OP}/reviews/{asked['id']}"
    assert inside.post(decide, {"decision": "refused", "answer": ""}).status_code == 422
    assert inside.post(decide, {"decision": "allowed"}).status_code == 204
    late = inside.post(decide, {"decision": "refused", "answer": "too late"})
    assert late.status_code == 409 and code(late) == "decided_already"
    assert shop.client.post(f"{shop.path}/brief/submit").status_code == 200
    assert reviews(shop) == []


def test_a_refusal_goes_away_with_its_words(shop: Shop, inside: Any) -> None:
    assert brief(shop, "Whisky and vodka from Europe.").status_code == 409
    assert brief(shop, "Hand-poured candles made from local beeswax.").status_code == 200
    assert reviews(shop) == []
    # A no of the operator is still there when the words come back.
    assert brief(shop, "Whisky and vodka from Europe.").status_code == 409
    [one] = reviews(shop)
    shop.client.post(f"{shop.path}/reviews/{one['id']}/objection", json={"text": "Why not?"})
    answer = {"decision": "refused", "answer": "The law does not allow it."}
    assert inside.post(f"{OP}/reviews/{one['id']}", answer).status_code == 204
    assert code(shop.client.post(f"{shop.path}/brief/submit")) == "forbidden"
    [one] = reviews(shop)
    assert one["answer"] == answer["answer"] and not one["can_object"]


def set_brief(shop: Shop, text: str) -> None:
    async def change() -> None:
        await shop.db["briefs"].update_many({}, {"$set": {"description": text}})

    shop.call(change)


def add(shop: Shop, name: str) -> dict:
    body = {
        "name": name, "description": "Made with care for every day.", "category": "Candles",
        "price_minor": 1200, "availability": "available",
    }  # fmt: skip
    answer = shop.client.post(f"{shop.path}/products", json=body)
    assert answer.status_code == 201, answer.text
    view = answer.json()
    done = shop.client.post(f"{shop.path}/catalog/approve", json={"version": view["version"]})
    assert done.status_code == 200, done.text
    return next(one for one in done.json()["products"] if one["name"] == name)


@pytest.fixture
def online(shop: Shop, products: list[dict]) -> Shop:
    show_version(shop, real=False)
    return shop


def publish(shop: Shop) -> Any:
    [version, *_] = shop.client.get(f"{shop.path}/versions").json()
    return shop.client.post(f"{shop.path}/versions/{version['id']}/deploy")


def test_publishing_waits_for_a_person(online: Shop, inside: Any) -> None:
    set_brief(online, "Old swords for collectors.")
    waiting = publish(online)
    assert waiting.status_code == 409 and code(waiting) == "review_needed"
    assert publish(online).status_code == 409  # asking twice makes one question
    [asked] = inside.client.get(f"{OP}/reviews").json()
    assert asked["rule"] == "Weapons and ammunition" and asked["by"] == "word"
    assert inside.post(f"{OP}/reviews/{asked['id']}", {"decision": "allowed"}).status_code == 204
    after = publish(online)
    assert after.status_code != 409 or code(after) not in ("review_needed", "forbidden")
    # A yes to the business is a yes to its products.
    assert add(online, "Long sword")["held"] is False


def test_a_clear_word_stops_a_later_publication(online: Shop) -> None:
    set_brief(online, "An online casino for phones.")
    assert code(publish(online)) == "forbidden"


def test_one_forbidden_product(online: Shop, shopper: Shopper, inside: Any) -> None:
    harmless = add(online, "Candle with honey")
    for name in ("Bottle of whisky", "Red wine"):  # clear, and unclear in a store online
        product = add(online, name)
        assert product["held"] is True
        public = online.records("stores")[0]["public_id"]
        listed = online.client.get(f"/storefront/v1/stores/{public}/products")
        assert listed.status_code == 200 and "Candle with honey" in listed.text
        assert name not in listed.text
        assert shopper.put(product).status_code == 409
    assert harmless["held"] is False
    states = {one["product"]: one["state"] for one in reviews(online)}
    assert states == {"Bottle of whisky": "refused", "Red wine": "waiting"}
    [asked] = inside.client.get(f"{OP}/reviews").json()
    assert asked["product"] == "Red wine"
    assert inside.post(f"{OP}/reviews/{asked['id']}", {"decision": "allowed"}).status_code == 204
    seen = online.client.get(f"{online.path}/products").json()["products"]
    assert {one["name"]: one["held"] for one in seen if one["name"] in states} == {
        "Bottle of whisky": True, "Red wine": False,
    }  # fmt: skip


def look_again(shop: Shop) -> None:
    async def run() -> None:
        await look_after_changed_rules(RuleData(shop.db))

    shop.call(run)


def new_rule(inside: Any, **words: list[str]) -> None:
    both = {"en": "Test rule", "so": "Xeer tijaabo"}
    body = {"name": both, "text": both, "clear": [], "unclear": [], "harmless": [], "on": True}
    assert inside.post(f"{OP}/rules", {**body, **words}).status_code == 201


def test_a_changed_rule_and_stores_online(online: Shop, shopper: Shopper, inside: Any) -> None:
    clear, unclear = add(online, "Purple lantern"), add(online, "Green lantern")
    look_again(online)
    new_rule(inside, clear=["purple lantern", "beeswax"], unclear=["green lantern"])
    look_again(online)
    asked = inside.client.get(f"{OP}/reviews").json()
    # The business and the unclear product wait for a person, and stay. Only the clear one goes.
    assert {(one["about"], one["by"]) for one in asked} == {
        ("brief", "new_rule"), ("product", "new_rule"),
    }  # fmt: skip
    assert shopper.put(unclear).status_code == 200
    assert shopper.put(clear).status_code == 409
    assert online.records("stores")[0]["public_access"] is True
    before = online.records("reviews")
    look_again(online)  # nothing has changed, so nothing is asked again
    assert online.records("reviews") == before


def test_the_operators_rules(shop: Shop, inside: Any) -> None:
    rules = inside.client.get(f"{OP}/rules").json()
    assert len(rules) == 10
    drinks = next(one for one in rules if one["name"]["en"] == "Alcohol and tobacco")
    path = f"{OP}/rules/{drinks.pop('id')}"
    drinks.pop("changed_at")
    tried = inside.post(f"{OP}/rules/try", {"text": "Vodka, and a green bottle"}).json()
    assert [(one["rule"], one["clear"]) for one in tried] == [("Alcohol and tobacco", True)]
    changed = {**drinks, "on": False}
    assert inside.client.put(path, json=changed).status_code == 204
    late = inside.client.put(path, json=changed)
    assert late.status_code == 409 and code(late) == "rule_changed"
    assert brief(shop, "Whisky and vodka from Europe.").status_code == 200
    public = shop.client.get(f"{API}/rules")
    assert len(public.json()["rules"]) == 9 and public.json()["changed_at"]
    assert "handgun" not in public.text  # the words are not public
    noted = [one["action"] for one in shop.records("operator_log")]
    assert "rule_changed" in noted


def test_a_changed_rule_ends_old_answers(shop: Shop, inside: Any) -> None:
    assert brief(shop, "Old swords for collectors.").status_code == 200

    async def ask() -> list[dict]:
        [store] = await shop.db["stores"].find().to_list()
        return await check_brief(StoreData(shop.db, store["_id"]), await one_brief())

    async def one_brief() -> dict:
        return await shop.db["briefs"].find_one({})

    [asked] = shop.call(ask)
    assert inside.post(f"{OP}/reviews/{asked['_id']}", {"decision": "allowed"}).status_code == 204
    assert [one["state"] for one in shop.call(ask)] == ["allowed"]
    rule = next(
        one for one in inside.client.get(f"{OP}/rules").json() if one["id"] == str(asked["rule_id"])
    )
    path = f"{OP}/rules/{rule.pop('id')}"
    rule.pop("changed_at")
    rule["clear"].append("old swords")
    assert inside.client.put(path, json=rule).status_code == 204
    assert [one["state"] for one in shop.call(ask)] == ["refused"]


def test_two_requests_make_one_question(shop: Shop) -> None:
    async def both() -> None:
        [store] = await shop.db["stores"].find().to_list()
        data = RuleData(shop.db)

        fields = {"found": "x", "by": "word", "at": datetime.now(UTC)}
        rule = FIRST[0]["_id"]
        await asyncio.gather(
            *(data.ask(store["_id"], rule, "brief", None, "waiting", fields) for _ in range(6))
        )

    shop.call(both)
    assert len(shop.records("reviews")) == 1


def test_only_the_owner(shop: Shop, owner: Any) -> None:
    assert brief(shop, "Whisky and vodka from Europe.").status_code == 409
    [one] = reviews(shop)
    path = f"{shop.path}/reviews"
    assert owner.client.get(path).status_code == 404
    body = {"text": "It is not mine."}
    assert owner.post(f"{path}/{one['id']}/objection", body).status_code == 404
    mine = owner.add_store("Wax")
    assert owner.post(f"{mine.path}/reviews/{one['id']}/objection", body).status_code == 404
    assert shop.client.post(f"{path}/{uuid4()}/objection", json=body).status_code == 404
    assert reviews(shop)[0]["can_object"] is True


def test_the_agent_only_asks(shop: Shop, inside: Any) -> None:

    shop.submit()

    async def concern(*names: str) -> list[dict]:
        [store] = await shop.db["stores"].find().to_list()
        data = StoreData(shop.db, store["_id"])
        rules = await data.rules.all()
        await _ask_a_person(data, list(names), rules)
        found = await shop.db["briefs"].find_one({})
        return await check_brief(data, found)

    assert shop.call(concern, "Something invented") == []
    [asked] = shop.call(concern, "gambling")
    assert (asked["state"], asked["by"]) == ("waiting", "agent")
    # A small change of the brief does not shake it off.
    assert brief(shop, "Hand-poured candles from beeswax, made here.").status_code == 200
    [again] = shop.call(concern, "Gambling")
    assert again["state"] == "waiting"
