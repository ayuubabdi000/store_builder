"""Taking a store offline, and putting it back (FR-308)."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import HostedData, LeavingData
from store_builder.deployments.gateway import create_shops
from store_builder.sandbox.provider import MOST_SHOPS
from tests.fakes.sandbox import FakeStore, page
from tests.filled import Owner, Store, new_owner
from tests.integration.test_deployments import add_version, publish, shoppers_see, view
from tests.integration.test_hosting import (  # noqa: F401 (fixtures)
    hosted,
    made,
    open_page,
    shops,
    store,
    until,
)
from tests.integration.test_provisioning import own_store
from tests.shop import API, Shop

BASE = "shops.localhost:8003"


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Iterator[Owner]:
    app.state.settings.deployment_provider = "server"
    yield new_owner(app, client, "amina@example.com")
    app.state.settings.deployment_provider = "fake"


@pytest.fixture
def gateway(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(
        create_shops(app.state.settings, FakeStore(lambda _: page("A page")), pause=0.02)
    ) as running:
        yield running


def offline(owner: Owner, store: Store) -> dict:  # noqa: F811
    answer = owner.post(f"{store.path}/offline")
    assert answer.status_code == 200, answer.text
    return answer.json()


def code(answer: object) -> str:
    return answer.json()["error"]["code"]  # type: ignore[attr-defined]


def test_offline_and_back(hosted: Shop, shops: TestClient, store: FakeStore) -> None:  # noqa: F811
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    assert view(hosted)["closed_for"] == []
    for _ in range(2):  # a second click changes nothing
        closed = hosted.post("offline")
        assert closed.status_code == 200 and closed.json()["closed_for"] == ["owner"]
    answer = open_page(shops, host)
    assert answer.status_code == 404 and "This store is closed" in answer.text
    assert "Bee" not in answer.text and "owner" not in answer.text.lower()
    until(lambda: store.open_now == 0)  # its place is free
    assert shoppers_see(hosted) == 404
    assert shops.get("/shop-api/cart", headers={"Host": host}).status_code == 404
    assert len(hosted.records("events", {"type": "store.closed"})) == 1
    # Nothing is lost for its owner.
    assert hosted.catalog()["products"] and view(hosted)["live_version"] == 1

    for _ in range(2):
        assert hosted.post("online").json()["closed_for"] == []
    until(lambda: open_page(shops, host).status_code == 200)
    assert view(hosted)["url"] == f"http://{host}"
    assert shoppers_see(hosted) == 200


def test_a_corrected_version_opens_the_store_again(
    hosted: Shop,  # noqa: F811
    shops: TestClient,  # noqa: F811
    store: FakeStore,  # noqa: F811
) -> None:
    publish(hosted, made(hosted))
    host = view(hosted)["url"].removeprefix("http://")
    hosted.post("offline")
    second = add_version(hosted)
    store.problem = {"problem": "build", "output": "x"}
    assert publish(hosted, second)["status"] == "failed"
    assert view(hosted)["closed_for"] == ["owner"]  # a failure never opens it
    assert "This store is closed" in open_page(shops, host).text
    store.problem = None
    assert publish(hosted, second)["status"] == "succeeded"
    assert view(hosted)["closed_for"] == []
    assert open_page(shops, host, "/store-version.json").json()["version"] == second


def test_a_store_that_was_never_online(shop: Shop) -> None:
    for action in ("offline", "online"):
        refused = shop.post(action)
        assert refused.status_code == 409 and code(refused) == "never_published"


def test_several_reasons(owner: Owner, gateway: TestClient) -> None:
    shop = owner.add_store("Honey")
    leaving = LeavingData(owner.db)
    offline(owner, shop)
    owner.call(leaving.close, shop.id, "operator")
    refused = owner.post(f"{shop.path}/online")
    assert refused.status_code == 409 and code(refused) == "blocked"
    owner.call(leaving.lift, shop.id, "operator")
    assert owner.record(shop)["closed_for"] == ["owner"]  # lifting a block does not open it
    host = f"{shop.address}.{BASE}"
    assert "This store is closed" in gateway.get("/", headers={"Host": host}).text
    assert owner.post(f"{shop.path}/online").status_code == 200
    assert "closed" not in gateway.get("/", headers={"Host": host}).text


def test_the_last_place_goes_to_one(app: FastAPI, client: TestClient, owner: Owner) -> None:
    others = new_owner(app, client, "others@example.com")
    for number in range(MOST_SHOPS - 1):
        others.add_store(f"Full{number}")
    waiting = [owner.add_store(f"Waiting{number}") for number in range(6)]
    for shop in waiting:
        offline(owner, shop)
    with ThreadPoolExecutor(6) as people:
        answers = list(people.map(lambda s: owner.post(f"{s.path}/online"), waiting))
    assert sorted(a.status_code for a in answers) == [200] + [409] * 5
    assert {code(a) for a in answers if a.status_code == 409} == {"no_place"}
    assert owner.call(HostedData(owner.db).count_others, waiting[0].id) <= MOST_SHOPS
    # A place that is given back can be used by somebody else.
    [winner] = [s for s, a in zip(waiting, answers, strict=True) if a.status_code == 200]
    offline(owner, winner)
    other = next(shop for shop in waiting if shop is not winner)
    assert owner.post(f"{other.path}/online").status_code == 200


def test_another_owner_reaches_nothing(app: FastAPI, client: TestClient, owner: Owner) -> None:
    shop = owner.add_store("Honey")
    stranger = new_owner(app, client, "stranger@example.com")
    for action in ("offline", "online", "deletion"):
        body = {"name": "Honey", "password": "a long test password"}
        assert stranger.post(f"{shop.path}/{action}", body).status_code == 404
    assert "closed_for" not in owner.record(shop)
    stranger.client.cookies.clear()
    assert stranger.post(f"{shop.path}/offline").status_code == 401


def test_the_list_of_stores_says_it(owner: Owner) -> None:
    shop = owner.add_store("Honey")
    offline(owner, shop)
    [seen] = owner.client.get(f"{API}/workspaces").json()
    assert seen["closed_for"] == ["owner"] and seen["delete_at"] is None


def test_an_old_store_without_the_new_field(shop: Shop) -> None:
    assert "closed_for" not in own_store(shop)
    assert view(shop)["closed_for"] == []
