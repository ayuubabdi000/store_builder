"""Downloading one's own data, and forgetting one shopper (FR-312, FR-314)."""

import csv
import io
import json
import zipfile
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.filled import PASSWORD, Owner, new_owner
from tests.shop import API, CONTACT

DOWNLOAD = f"{API}/account/download"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


def get(owner: Owner) -> zipfile.ZipFile:
    answer = owner.post(DOWNLOAD, {"password": PASSWORD})
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "application/zip"
    assert "attachment" in answer.headers["content-disposition"]
    assert answer.headers["cache-control"] == "no-store"
    file = zipfile.ZipFile(io.BytesIO(answer.content))
    assert file.testzip() is None
    return file


def change(owner: Owner, collection: str, query: dict, fields: dict) -> None:
    async def go() -> None:
        done = await owner.db[collection].update_one(query, {"$set": fields})
        assert done.matched_count == 1

    owner.call(go)


def test_all_that_belongs_to_a_person(app: FastAPI, client: TestClient, owner: Owner) -> None:
    honey, wax = owner.add_store("Honey"), owner.add_store("Wax", online=False)
    assert owner.client.put(f"{honey.path}/contact", json=CONTACT).status_code == 200
    stranger = new_owner(app, client, "stranger@example.com")
    secret = stranger.add_store("Strangers")
    change(owner, "orders", {"store_id": honey.id}, {"customer_name": "=1+1 <b>Asha</b>"})
    file = get(owner)
    names = file.namelist()
    assert {"index.html", "data.json", "honey/orders.csv", "wax/products.csv"} <= set(names)
    assert not any(name.startswith(("/", "..")) or "\\" in name for name in names)
    data = json.loads(file.read("data.json"))
    assert data["account"]["email"] == "amina@example.com"
    assert [store["name"] for store in data["stores"]] == ["Honey", "Wax"]
    [first, _] = data["stores"]
    assert first["address"].endswith(f"{honey.address}.shops.localhost:8003")
    assert first["brief"]["description"] == "secret plan"
    assert first["contact"]["name"] == CONTACT["name"]
    assert first["brand"]["name"] == "Honey" and first["products"][0]["name"] == "Hat"
    assert first["orders"][0]["total"] == "2.00"
    # The pictures themselves, and not only their names.
    [picture] = [name for name in names if name.startswith("honey/pictures/")]
    assert file.read(picture) == b"x"
    # A text from a shopper is neither a formula in a table nor a part of the page.
    rows = list(csv.reader(io.StringIO(file.read("honey/orders.csv").decode("utf-8-sig"))))
    assert any("'=1+1" in cell for cell in rows[1])
    html = file.read("index.html").decode()
    assert "&lt;b&gt;Asha" in html and "<b>Asha" not in html
    # Nothing of anybody else, and nothing that is secret.
    whole = "".join(file.read(name).decode(errors="replace") for name in names)
    for word in ("Strangers", "stranger@", secret.address, "password", "argon2", "token"):
        assert word not in whole, word
    assert wax.name in whole


def test_long_lists_are_complete(owner: Owner) -> None:
    honey = owner.add_store("Honey")

    async def many() -> None:
        [order] = await owner.db["orders"].find({"store_id": honey.id}).to_list()
        copies = []
        for number in range(2, 1203):
            copies.append({**order, "_id": __import__("uuid").uuid4(), "number": number})
            copies[-1]["cart_id"] = copies[-1]["_id"]
        await owner.db["orders"].insert_many(copies)

    owner.call(many)
    orders = json.loads(get(owner).read("data.json"))["stores"][0]["orders"]
    assert [one["number"] for one in orders] == list(range(1, 1203))


def test_two_stores_with_the_same_name(owner: Owner) -> None:
    owner.add_store("Honey")
    owner.add_store("Honey")
    assert {"honey/orders.csv", "honey-2/orders.csv"} <= set(get(owner).namelist())


def test_it_needs_the_password_and_has_a_limit(owner: Owner) -> None:
    refused = owner.post(DOWNLOAD, {"password": "not my password"})
    assert refused.status_code == 403
    for _ in range(3):
        get(owner)
    assert owner.post(DOWNLOAD, {"password": PASSWORD}).status_code == 429


def test_it_works_while_the_account_is_being_deleted(owner: Owner) -> None:
    owner.add_store("Honey")
    owner.post(f"{API}/account/deletion", {"password": PASSWORD})
    assert "honey/orders.csv" in get(owner).namelist()


def test_a_person_without_stores(owner: Owner) -> None:
    assert json.loads(get(owner).read("data.json"))["stores"] == []


def test_forgetting_one_shopper(app: FastAPI, client: TestClient, owner: Owner) -> None:
    honey, wax = owner.add_store("Honey"), owner.add_store("Wax")
    stranger = new_owner(app, client, "stranger@example.com")
    path = f"{honey.path}/orders/1/forget"
    assert stranger.post(path).status_code == 404
    for _ in range(2):
        assert owner.post(path).status_code == 204
    for unknown in ("2", "x", "0"):
        assert owner.post(f"{honey.path}/orders/{unknown}/forget").status_code in (404, 422)

    def seen(store: Any) -> dict:
        return owner.client.get(f"{store.path}/orders").json()["orders"][0]

    order = seen(honey)
    assert order["customer_name"] is order["customer_email"] is None
    assert order["total_minor"] == 200 and order["number"] == 1
    assert seen(wax)["customer_name"] == "Asha"  # the same number in another store
