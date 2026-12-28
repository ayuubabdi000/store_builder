"""Public reviews, only from delivered real orders (006, FR-527 to FR-529)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.commerce.product_reviews import CONTACT
from tests.integration.test_discounts import real
from tests.integration.test_helpers import join
from tests.integration.test_operator import OP, boss, code, inside, owner, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_photos import place
from tests.integration.test_receipts import pay, step
from tests.real import order_now, send
from tests.shop import Shop


def write(shopper: Shopper, place: str, product: dict, **more: str) -> Any:
    fields = {"do": "review", "product": product["id"], "stars": "2", "public": "yes",
              "text": "It smells of nothing.", **more}  # fmt: skip
    return send(shopper, place, fields)


def public(shop: Shop, product: dict) -> list[dict]:
    [record] = shop.records("stores")
    [slug] = {one["slug"] for one in shop.records("products", {"name": product["name"]})}
    return shop.client.get(f"/storefront/v1/stores/{record['public_id']}/reviews/{slug}").json()


def mine(shop: Shop) -> dict:
    return shop.client.get(f"{shop.path}/product-reviews").json()


def test_a_bad_review_is_shown_whole(
    real: Shop, shopper: Shopper, products: list[dict], place: str
) -> None:
    assert write(shopper, place, products[0]).status_code == 303
    [seen] = public(real, products[0])
    assert (seen["stars"], seen["text"], seen["reply"]) == (2, "It smells of nothing.", None)
    assert set(seen) == {"stars", "text", "language", "month", "reply"} and len(seen["month"]) == 7
    [record] = real.records("stores")
    path = f"/storefront/v1/stores/{record['public_id']}/products"
    shown = {one["id"]: one["stars"] for one in real.client.get(path).json()}
    assert shown[products[0]["id"]] == {"count": 1, "average": 2.0}
    assert shown[products[1]["id"]] is None
    [slug] = {one["slug"] for one in real.records("products", {"name": products[0]["name"]})}
    page = shopper.client.get(f"/-/reviews?product={slug}").text
    assert "It smells of nothing." in page and "2 of 5 stars" in page and "Amina" not in page
    assert mine(real)["average"] == 2.0


def test_who_can_write(real: Shop, gateway: TestClient, products: list[dict]) -> None:
    one = Shopper(gateway, "bee")
    place = order_now(real, one, products[0])
    assert write(one, place, products[0]).status_code == 422  # not delivered yet
    pay(real, 1)
    assert step(real, 1, "delivered").status_code == 200
    assert write(one, place, products[1]).status_code == 422  # never bought
    for wrong in ({"stars": "6"}, {"stars": ""}, {"public": ""}, {"text": "x" * 1001}):
        assert write(one, place, products[0], **wrong).status_code == 422, wrong
    assert real.records("product_reviews") == []
    assert write(one, place, products[0]).status_code == 303
    assert write(one, place, products[0], stars="5").status_code == 303  # pressed twice
    assert [seen["stars"] for seen in public(real, products[0])] == [2]
    # The same number in another order counts once, and another number is somebody else.
    again = Shopper(gateway, "bee")
    second = order_now(real, again, products[0])
    third = order_now(real, Shopper(gateway, "bee"), products[0], phone="+252 61 1111111")
    for number in (2, 3):
        pay(real, number)
        assert step(real, number, "delivered").status_code == 200
    refused = write(again, second, products[0], stars="5")
    assert refused.status_code == 422 and "reviewed this product already" in refused.text
    assert write(again, third, products[0], stars="5").status_code == 303
    assert mine(real)["count"] == 2


def test_contacts_are_not_accepted(
    real: Shop, shopper: Shopper, products: list[dict], place: str
) -> None:
    for text in ("Call 061 765 4321", "me@example.com", "see www.other.so", "Buy at other.com"):
        assert CONTACT.search(text), text
        answer = write(shopper, place, products[0], text=text)
        assert answer.status_code == 422 and text in answer.text, text
    for fine in ("Good. Very good!", "5 of 5, burns 40 hours", "Paid 12.50, arrived in 2-3 days"):
        assert not CONTACT.search(fine), fine


def test_taking_it_back(real: Shop, shopper: Shopper, products: list[dict], place: str) -> None:
    write(shopper, place, products[0])
    assert "Remove my review" in shopper.client.get(place).text
    body = {"do": "take-back", "product": products[0]["id"]}
    assert send(shopper, place, body).status_code == 303
    assert public(real, products[0]) == [] and real.records("product_reviews") == []


def test_the_owner_answers_and_reports(
    app: FastAPI, real: Shop, shopper: Shopper, products: list[dict], place: str, inside: Any,
    owner: Any,
) -> None:  # fmt: skip
    write(shopper, place, products[0], text="The owner is an idiot.")
    [one] = mine(real)["reviews"]
    path = f"{real.path}/product-reviews/{one['id']}"
    said = real.client.put(f"{path}/reply", json={"text": "I am sorry. A new one is on its way."})
    assert said.status_code == 200
    assert public(real, products[0])[0]["reply"] == "I am sorry. A new one is on its way."
    assert real.client.put(f"{path}/reply", json={"text": "Call 061 765 4321"}).status_code == 422
    # Nothing in the program lets an owner remove, hide, or change one.
    for method in ("DELETE", "PATCH", "PUT", "POST"):
        assert real.client.request(method, path, json={}).status_code in (404, 405)
    assert real.client.post(f"{path}/report", json={"reason": "bad"}).status_code == 422
    assert real.client.post(f"{path}/report", json={"reason": "insult"}).status_code == 200
    assert code(real.client.post(f"{path}/report", json={"reason": "insult"})) == "reported_already"
    assert len(public(real, products[0])) == 1  # still there until the decision
    helper = join(app, real, orders=True)
    assert helper.get(f"{real.path}/product-reviews").status_code == 200
    assert owner.client.get(f"{real.path}/product-reviews").status_code == 404

    [asked] = inside.client.get(f"{OP}/product-reviews").json()
    assert (asked["reason"], asked["text"]) == ("insult", "The owner is an idiot.")
    decide = f"{OP}/product-reviews/{asked['id']}"
    assert inside.post(decide, {"decision": "removed", "why": ""}).status_code == 422
    body = {"decision": "removed", "why": "It is an insult."}
    assert inside.post(decide, body).status_code == 204
    assert code(inside.post(decide, body)) == "decided_already"
    assert public(real, products[0]) == []
    [seen] = mine(real)["reviews"]
    assert (seen["shown"], seen["text"], seen["report"]["why"]) == (False, "", "It is an insult.")
    assert "It is an insult." in shopper.client.get(place).text
    # Removed for a reason stays removed.
    send(shopper, place, {"do": "take-back", "product": products[0]["id"]})
    write(shopper, place, products[0], text="Again!")
    assert public(real, products[0]) == []
