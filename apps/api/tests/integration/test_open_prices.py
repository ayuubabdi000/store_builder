"""Prices that everybody can read, and an example store that takes no orders (008, FR-716, US7)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.credits.prices import FIRST
from store_builder.operator.proof import new_secret
from tests.conftest import ORIGIN
from tests.crediting import switch_on
from tests.integration.test_operator import OP, code
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_plans import PAID
from tests.real import details, go_real, real_orders, send, show_version
from tests.shop import API, Shop

PACK = {"credits": 500, "price_minor": 500, "currency": "USD"}


@pytest.fixture
def boss(app: FastAPI, shop: Shop) -> Iterator[Shop]:
    """The operator, who has a store like everybody else."""
    import time

    from store_builder.operator.proof import code_at

    settings, made = app.state.settings, new_secret()
    before = settings.operator_account, settings.operator_secret
    settings.operator_account, settings.operator_secret = "owner@example.com", SecretStr(made)
    proof = shop.client.post(f"{OP}/proof", json={"code": code_at(made, time.time())})
    assert proof.status_code == 204
    yield shop
    settings.operator_account, settings.operator_secret = before


@pytest.fixture
def anybody(app: FastAPI, shop: Shop) -> TestClient:
    """Without an account, and without any cookie."""
    person = TestClient(app, headers={"Origin": ORIGIN})
    person.portal = shop.client.portal
    return person


def sell(boss: Shop) -> None:
    assert boss.client.post(f"{OP}/plans", json={**PAID, "credits": 300}).status_code == 201
    assert boss.client.post(f"{OP}/plans", json={**PAID, "name": "Old"}).status_code == 201
    assert boss.client.put(f"{OP}/credits", json={"pack": PACK}).status_code == 200


def store_id(shop: Shop) -> str:
    [one] = shop.records("stores")
    return str(one["_id"])


def choose(boss: Shop, which: str | None) -> Any:
    return boss.client.put(f"{OP}/credits/example", json={"store": which})


def prices(person: TestClient) -> Any:
    return person.get(f"{API}/prices")


def test_nothing_before_a_day_is_chosen(boss: Shop, anybody: TestClient) -> None:
    sell(boss)
    assert prices(anybody).status_code == 404


@pytest.mark.parametrize("days", [40, -1])
def test_everybody_can_read_all_prices(boss: Shop, anybody: TestClient, days: int) -> None:
    sell(boss)
    boss.call(switch_on, boss.db, datetime.now(UTC) + timedelta(days=days))
    found = prices(anybody).json()
    [plan] = found["plans"]  # and not the one without credits
    assert plan == {"name": "Small", "price_minor": 999, "currency": "USD", "months": 1,
                    "credits": 300, "stores": 5, "online": 2, "reserved": 0,
                    "reserved_room": None}  # fmt: skip
    assert found["pack"] == PACK and found["work"] == FIRST
    assert found["next_prices"] is None and found["example"] is None
    dearer = {"credits": {**FIRST, "edit_store": 20}}
    assert boss.client.put(f"{OP}/prices", json=dearer).status_code == 200
    assert prices(anybody).json()["next_prices"]["credits"] == {"edit_store": 20}


def test_nothing_about_costs_or_people(boss: Shop, anybody: TestClient) -> None:
    sell(boss)
    boss.call(switch_on, boss.db)
    each = {"input": 7_654_321, "output": 1, "search": 1, "picture": 1}
    assert boss.client.put(f"{OP}/provider-costs", json=each).status_code == 200
    text = prices(anybody).text
    for word in ("7654321", "cost", "brings", "percent", "owner@", "account", "how_to_pay"):
        assert word not in text


# The example


def test_choosing_the_example(boss: Shop, anybody: TestClient, products: list[dict]) -> None:
    boss.call(switch_on, boss.db)
    [mine] = boss.client.get(f"{OP}/credits").json()["stores"]
    assert mine == {"id": store_id(boss), "name": "Shop"}
    assert choose(boss, mine["id"]).status_code == 200
    assert boss.client.get(f"{OP}/credits").json()["example"] == mine["id"]
    shown = prices(anybody).json()["example"]
    assert anybody.get(f"{API}/example").json() == shown  # for the front page
    assert shown["url"].endswith("://bee.shops.localhost:8003") and shown["name"] == "Shop"
    assert shown["idea"] == "Hand-poured candles made from local beeswax."
    assert "example_store_chosen" in boss.client.get(f"{OP}/log").text
    assert choose(boss, None).status_code == 200
    assert prices(anybody).json()["example"] is None


def test_an_example_that_is_closed_is_not_shown(
    boss: Shop, anybody: TestClient, products: list[dict]
) -> None:
    boss.call(switch_on, boss.db)
    choose(boss, store_id(boss))
    assert boss.client.post(f"{boss.path}/offline").status_code == 200
    assert prices(anybody).json()["example"] is None
    assert anybody.get(f"{API}/example").status_code == 404


def test_only_an_own_store_that_is_online(boss: Shop) -> None:
    assert code(choose(boss, str(uuid4()))) == "not_online"
    assert code(choose(boss, store_id(boss))) == "not_online"  # it was never published
    assert choose(boss, "x").status_code == 422


def test_only_the_operator_chooses(shop: Shop, products: list[dict]) -> None:
    assert choose(shop, store_id(shop)).status_code == 404


@pytest.mark.parametrize("real", [False, True])
def test_the_example_takes_no_order(
    boss: Shop, shopper: Shopper, products: list[dict], real: bool
) -> None:
    """Whether it was made for tests or for real orders: nothing is asked, and nothing is saved."""
    if real:
        go_real(boss)
        given = details(boss)
    else:
        show_version(boss, real=False)
        given = {"name": "Asha Noor", "phone": "0612345678"}
    assert choose(boss, store_id(boss)).status_code == 200
    assert shopper.put(products[0]).status_code == 200
    led = shopper.client.get("/checkout", follow_redirects=False)
    assert led.status_code == 303 and led.headers["location"] == "/-/order"
    before = [len(boss.records(name)) for name in ("orders", "stock", "code_uses", "messages")]
    asked = shopper.client.get("/-/order")
    assert asked.status_code == 200 and "This store is an example" in asked.text
    assert "<input" not in asked.text and "<form" not in asked.text
    for do in ("check", "order", "change"):
        answer = send(shopper, "/-/order", {**given, "do": do})
        assert "This store is an example" in answer.text and "<input" not in answer.text
    refused = shopper.order()
    assert refused.status_code == 409 and code(refused) == "example"
    after = [len(boss.records(name)) for name in ("orders", "stock", "code_uses", "messages")]
    assert before == after and boss.records("orders") == []
    assert "Asha" not in str(boss.records("carts"))


def test_in_somali(boss: Shop, app: FastAPI, shopper: Shopper, products: list[dict]) -> None:
    choose(boss, store_id(boss))
    before, app.state.settings.languages = app.state.settings.languages, "en,so"
    try:
        shown = shopper.client.get("/-/order?lang=so")
        assert shown.status_code == 200 and "This store is an example" not in shown.text
    finally:
        app.state.settings.languages = before


def test_afterwards_it_takes_orders_again(
    boss: Shop, shopper: Shopper, products: list[dict]
) -> None:
    choose(boss, store_id(boss))
    choose(boss, None)
    shopper.put(products[0])
    assert shopper.order().status_code == 201


def test_other_stores_are_not_touched(
    app: FastAPI, client: TestClient, checkpoints: Any, gateway: TestClient, boss: Shop,
    products: list[dict],
) -> None:  # fmt: skip
    from tests.integration.test_orders import publish

    choose(boss, store_id(boss))
    other_client = TestClient(app, headers={"Origin": ORIGIN})
    other_client.portal = client.portal
    other = Shop(app, other_client, checkpoints, "other@example.com")
    [candle, *_] = publish(other, "ant")
    person = Shopper(gateway, "ant")
    person.put(candle)
    assert person.order().status_code == 201
