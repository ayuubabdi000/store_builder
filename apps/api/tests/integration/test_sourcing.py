"""The owner's numbers, and the question before a loss (011, FR-1008 to FR-1010, SC-1003)."""

# ruff: noqa: F401 (the fixtures come from other tests)

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI

from store_builder.commerce.table import write_table
from store_builder.marketplace.catalog import RATES
from store_builder.models_gateway.stand_in import StandInModel
from tests.integration.test_discounts import time
from tests.integration.test_helpers import join
from tests.integration.test_product_search import latest
from tests.shop import Shop

KEEP = ("name", "description", "category", "price_minor", "attributes", "options", "variants")
FREE = {"kilo_minor": 0, "kilo_currency": "USD", "customs": 0}


@pytest.fixture
def ready(shop: Shop) -> Shop:
    """Two products without versions: each costs 5.00 at the supplier and is sold for 15.00."""
    shop.make_products()

    async def same() -> None:
        ids = [one["_id"] for one in await shop.db["products"].find({}).to_list()]
        await shop.db["products"].update_many(
            {}, {"$set": {"price_minor": 1500, "options": [], "variants": [], "needs": []}}
        )
        await shop.db["products"].delete_many({"_id": {"$in": ids[2:]}})
        await shop.db["product_sources"].delete_many({"product_id": {"$in": ids[2:]}})
        await shop.db["product_sources"].update_many(
            {},
            {
                "$set": {"cost_minor": 500, "cost_currency": "USD", "min_quantity": 20},
                "$unset": {"variant_costs": "", "weight_grams": ""},
            },
        )

    shop.call(same)
    assert len(products(shop)) == 2
    return shop


def products(shop: Shop) -> list[dict[str, Any]]:
    return shop.catalog()["products"]


def put(shop: Shop, path: str, body: Any) -> Any:
    return shop.client.put(f"{shop.path}/{path}", json=body)


def say(shop: Shop, **body: Any) -> dict[str, Any]:
    revision = shop.client.get(f"{shop.path}/sourcing").json()["revision"]
    answer = put(shop, "sourcing", {**body, "revision": revision})
    assert answer.status_code == 200, answer.text
    return answer.json()


def costs(shop: Shop, product: dict[str, Any], **body: Any) -> dict[str, Any]:
    answer = put(shop, f"products/{product['id']}/costs", body)
    assert answer.status_code == 200, answer.text
    return next(p for p in answer.json()["products"] if p["id"] == product["id"])["costs"]


def edit(shop: Shop, product: dict[str, Any], client: Any = None, **changes: Any) -> Any:
    now = next(one for one in products(shop) if one["id"] == product["id"])
    body = {**{name: now[name] for name in KEEP}, "revision": now["revision"], **changes}
    return (client or shop.client).patch(f"{shop.path}/products/{product['id']}", json=body)


def losses(answer: Any) -> list[tuple[int, int, bool]]:
    assert answer.status_code == 409, answer.text
    error = answer.json()["error"]
    assert error["code"] == "below_cost"
    return [(one["lost_minor"], one["pieces"], one["complete"]) for one in error["losses"]]


# The owner's numbers


def test_nothing_is_known_at_first(ready: Shop) -> None:
    said = ready.client.get(f"{ready.path}/sourcing").json()
    assert said == {
        "margin": None, "kilo_minor": None, "kilo_currency": None, "customs": None, "revision": 0,
        "currencies": list(RATES), "rates_day": "2026-12-23",
    }  # fmt: skip
    first = products(ready)[0]["costs"]
    assert (first["piece"], first["shipping"], first["customs"]) == (500, None, None)
    assert first["complete"] is False and first["earned"] is None
    assert first["at_least_lost"] is None and first["suggested"] == 1500
    assert first["first_order"] == 10_000


def test_all_products_follow_except_those_with_their_own(ready: Shop) -> None:
    one, two = products(ready)
    say(ready, kilo_minor=1000, kilo_currency="USD", customs=10, margin=50)
    assert costs(ready, one, weight_grams=200)["known"] == 770
    own = costs(ready, two, shipping_minor=300, shipping_currency="USD", customs=0)
    assert (own["known"], own["earned"], own["suggested"]) == (800, 700, 1600)
    say(ready, kilo_minor=2000, kilo_currency="USD", customs=10)
    first, second = (p["costs"] for p in products(ready))
    assert (first["known"], first["earned"]) == (990, 510)
    assert second["known"] == 800
    # Nothing at all again: then it is as the whole store, and the weight is not known.
    again = costs(ready, two)
    assert again["shipping"] is None and set(again["given"].values()) == {None}
    assert len(ready.records("product_costs")) == 1


def test_a_product_of_the_owner_can_have_a_cost(ready: Shop) -> None:
    body = {"name": "By hand", "description": "Mine.", "category": "Candles", "price_minor": 900}
    made = ready.client.post(f"{ready.path}/products", json=body)
    mine = next(one for one in made.json()["products"] if one["name"] == "By hand")
    assert mine["private"] is None and mine["costs"]["piece"] is None
    say(ready, **FREE)
    known = costs(ready, mine, own_minor=250, own_currency="USD")
    assert (known["piece"], known["earned"]) == (250, 650)


@pytest.mark.parametrize(
    "wrong",
    [
        {"margin": 0}, {"margin": 91}, {"customs": 201}, {"customs": -1}, {"kilo_minor": 5},
        {"kilo_currency": "USD"}, {"kilo_minor": 5, "kilo_currency": "XXX"}, {"secret": 1},
    ],
)  # fmt: skip
def test_wrong_numbers(ready: Shop, wrong: dict[str, Any]) -> None:
    assert put(ready, "sourcing", {**wrong, "revision": 0}).status_code == 422


def test_wrong_costs(ready: Shop) -> None:
    path = f"products/{products(ready)[0]['id']}/costs"
    for wrong in ({"own_minor": 5}, {"shipping_currency": "USD"}, {"weight_grams": 0}):
        assert put(ready, path, wrong).status_code == 422
    assert put(ready, f"products/{uuid4()}/costs", {"customs": 1}).status_code == 404


def test_two_windows(ready: Shop) -> None:
    assert put(ready, "sourcing", {"margin": 20, "revision": 0}).json()["revision"] == 1
    for old in (0, 5):
        answer = put(ready, "sourcing", {"margin": 30, "revision": old})
        assert answer.json()["error"]["code"] == "changed_elsewhere"
    after = put(ready, "sourcing", {"customs": 5, "revision": 1}).json()
    assert (after["margin"], after["customs"], after["revision"]) == (None, 5, 2)


def test_helpers_get_none_of_it(app: FastAPI, ready: Shop) -> None:
    say(ready, **FREE)
    helper = join(app, ready, products=True, orders=True)
    seen = helper.get(f"{ready.path}/products").json()["products"]
    assert [one["costs"] for one in seen] == [None, None]
    assert helper.get(f"{ready.path}/sourcing").status_code == 403


# The question before a loss


def test_a_new_price(ready: Shop) -> None:
    one = products(ready)[0]
    say(ready, **FREE)
    assert edit(ready, one, price_minor=500).status_code == 200  # nothing earned, nothing lost
    before = ready.records("products")
    assert losses(edit(ready, one, price_minor=450)) == [(50, 1, True)]
    # Only who has read exactly this loss goes on.
    for agreed in (49, 51, 0, -50):
        assert losses(edit(ready, one, price_minor=450, loss_agreed=agreed)) == [(50, 1, True)]
    assert ready.records("products") == before
    assert edit(ready, one, price_minor=450, loss_agreed=50).status_code == 200
    # Another word in its text is no new price, and more money is still a loss.
    assert edit(ready, one, name="Another name").status_code == 200
    assert losses(edit(ready, one, price_minor=460)) == [(40, 1, True)]
    assert "loss_agreed" not in str(ready.records("products"))


def test_what_is_known_alone_can_be_too_much(ready: Shop) -> None:
    assert losses(edit(ready, products(ready)[0], price_minor=400)) == [(100, 1, False)]


def test_tax_belongs_to_the_question(ready: Shop) -> None:
    one = products(ready)[0]
    say(ready, **FREE)
    selling = ready.client.get(f"{ready.path}/selling").json()

    tax = {"rate": 1600, "number": "P051", "address": "Main Street 1", "revision": 0}
    tax["revision"] = selling["revision"]
    assert put(ready, "selling/tax", tax).status_code == 200
    # Of 5.50, 4.74 are left.
    assert losses(edit(ready, one, price_minor=550)) == [(26, 1, True)]
    assert edit(ready, one, price_minor=550, tax_free=True).status_code == 200
    assert losses(edit(ready, one, tax_free=False)) == [(26, 1, True)]


def test_approving(ready: Shop) -> None:
    say(ready, **FREE)

    async def cheap() -> None:
        await ready.db["products"].update_many({}, {"$set": {"price_minor": 300}})

    ready.call(cheap)
    version = ready.catalog()["version"]
    assert losses(ready.post("catalog/approve", {"version": version})) == [(200, 1, True)] * 2
    assert not any(one["approved"] for one in products(ready))
    wrong = ready.post("catalog/approve", {"version": version, "loss_agreed": 200})
    assert wrong.status_code == 409
    done = ready.post("catalog/approve", {"version": version, "loss_agreed": 400})
    assert done.status_code == 200 and done.json()["approved"]


def test_a_lowered_price(ready: Shop) -> None:
    one = products(ready)[0]
    say(ready, **FREE)
    path = f"products/{one['id']}/lowered"
    assert put(ready, path, time(value=60)).status_code == 200  # 6.00
    # Also one that begins only next week.
    later = time(begins=7, ends=9, value=70)
    assert losses(put(ready, path, later)) == [(50, 1, True)]
    assert put(ready, path, {**later, "loss_agreed": 50}).status_code == 200
    assert "loss_agreed" not in str(ready.records("products"))
    # The usual price alone would be enough, but not with this discount.
    assert losses(edit(ready, one, price_minor=1400)) == [(80, 1, True)]


def test_codes(ready: Shop) -> None:
    say(ready, **FREE)

    def add(**body: Any) -> Any:
        return ready.client.post(f"{ready.path}/codes", json=time(**body))

    assert add(word="FAIR", value=60).status_code == 201
    assert losses(add(word="EID", value=70)) == [(50, 1, True)] * 2
    assert not [one for one in ready.records("codes") if one["word"] == "EID"]
    made = add(word="EID", value=70, loss_agreed=100)
    assert made.status_code == 201, made.text
    # A sum off the whole order: 11.00 of one piece, or of the two that it needs.
    assert losses(add(word="SUM", kind="sum", value=1100)) == [(100, 1, True)] * 2
    assert add(word="SUM", kind="sum", value=1100, smallest_minor=2000).status_code == 201
    assert losses(add(word="SUMS", kind="sum", value=2100, smallest_minor=2000)) == (
        [(100, 2, True)] * 2
    )
    fair = next(one for one in made.json()["codes"] if one["word"] == "FAIR")
    change = time(value=80, revision=fair["revision"])
    assert losses(put(ready, f"codes/{fair['id']}", change)) == [(200, 1, True)] * 2
    assert put(ready, f"codes/{fair['id']}", {**change, "on": False}).status_code == 200
    agreed = {**change, "revision": fair["revision"] + 1, "loss_agreed": 400}
    assert put(ready, f"codes/{fair['id']}", agreed).status_code == 200
    assert "loss_agreed" not in str(ready.records("codes"))


def test_a_table(ready: Shop) -> None:
    say(ready, **FREE)
    one, two = products(ready)
    rows: list[list[Any]] = [["name", "price"], [one["name"], "4.00"], [two["name"], "15.00"]]
    data = write_table(rows).encode()
    path = f"{ready.path}/products/table"
    seen = ready.client.post(f"{path}/look", content=data).json()
    assert seen["mistakes"] == []
    ask = {"mark": seen["mark"], "known": "change"}
    assert losses(ready.client.post(path, params=ask, content=data)) == [(100, 1, True)]
    left = ready.client.post(path, params={**ask, "known": "leave"}, content=data)
    assert left.status_code == 200
    assert products(ready)[0]["price_minor"] == 1500
    done = ready.client.post(path, params={**ask, "loss_agreed": 100}, content=data)
    assert done.status_code == 200, done.text
    assert {p["id"]: p["price_minor"] for p in products(ready)}[one["id"]] == 400


def test_a_helper_learns_no_amount(app: FastAPI, ready: Shop) -> None:
    say(ready, **FREE)
    one = products(ready)[0]
    helper = join(app, ready, products=True)
    for agreed in (None, 50):
        answer = edit(ready, one, helper, price_minor=450, loss_agreed=agreed)
        assert answer.status_code == 409
        error = answer.json()["error"]
        assert error["code"] == "below_cost_for_owner" and "losses" not in error
        assert "50" not in answer.text and "500" not in answer.text
    assert edit(ready, one, helper, price_minor=1400).status_code == 200


# Suggested prices


def search(shop: Shop) -> dict[str, Any]:
    assert shop.post("product-searches", {"words": "beeswax pillar candle"}).status_code == 202
    assert shop.work(StandInModel())["status"] == "succeeded"
    return latest(shop)


def test_the_suggested_price_follows_the_owner(ready: Shop) -> None:
    found = next(one for one in search(ready)["results"] if one["marketplace"] == "alibaba")
    assert found["suggested_price_minor"] == 3 * found["cost_minor"]
    say(ready, **FREE, margin=80)
    again = next(one for one in latest(ready)["results"] if one["listing_id"] ==
                 found["listing_id"])  # fmt: skip
    assert again["suggested_price_minor"] == 5 * found["cost_minor"]
    choice = {"marketplace": "alibaba", "listing_id": found["listing_id"], "category": "Candles"}
    job = ready.client.get(f"{ready.path}/product-searches").json()["latest"]["id"]
    assert ready.post(f"product-searches/{job}/add", choice).status_code == 202
    assert ready.work(StandInModel())["status"] == "succeeded"
    new = next(p for p in products(ready) if (p["private"] or {}).get("listing_id") ==
               found["listing_id"])  # fmt: skip
    assert new["price_minor"] >= 5 * found["cost_minor"]
    assert new["costs"]["complete"] and new["costs"]["earned"] > 0


def test_weight_and_versions_are_kept(shop: Shop) -> None:
    shop.make_products()
    sources = shop.records("product_sources")
    assert any("weight_grams" in one for one in sources)
    seen = {one["id"]: one["costs"] for one in products(shop)}
    for one in sources:
        shown = seen.get(str(one["product_id"]))
        if shown and "weight_grams" in one:
            assert shown["weight_grams"] == one["weight_grams"]
            assert shown["weight_from"] == "marketplace"


def test_fresh_rates_count_at_once(ready: Shop) -> None:
    now = datetime.now(UTC)
    rates = {name: str(value) for name, value in RATES.items()} | {"EUR": "0.5"}
    record = {"_id": "2026-12-29", "made_at": now, "read_at": now, "rates": rates,
              "delete_at": now + timedelta(days=1)}  # fmt: skip
    ready.call(ready.db["exchange_rates"].insert_one, record)
    say(ready, kilo_minor=100, kilo_currency="EUR", customs=0)
    first = costs(ready, products(ready)[0], weight_grams=1000)
    assert (first["shipping"], first["rate_day"]) == (200, "2026-12-29")
