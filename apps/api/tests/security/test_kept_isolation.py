"""What is kept for one never reaches another one who must not see it (015, FR-1403)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any

import pytest
from fastapi.testclient import TestClient

from store_builder.deployments.gateway import asked_of
from store_builder.deployments.kept import Kept
from tests.fakes.sandbox import FakeStore
from tests.integration.test_deployments import publish, view
from tests.integration.test_hosting import hosted, made, open_page
from tests.integration.test_many_visitors import host, now, shops, store
from tests.shop import Shop


def test_two_stores_and_their_versions(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    """The same path at a made-up address, and at the number of a version, shows nothing."""
    now[0] += 60
    assert open_page(shops, host, "/products").status_code == 200
    other = "another-" + host
    assert open_page(shops, other, "/products").status_code == 404
    [deployment] = hosted.records("deployments")
    number = f"{deployment['_id'].hex}.{host.partition('.')[2]}"
    assert open_page(shops, number, "/products").status_code == 404


def test_nothing_about_a_person_gets_into_a_page(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    now[0] += 60
    secret = {
        "Cookie": "__Host-cart=mine",
        "Authorization": "Bearer mine",
        "X-Forwarded-For": "41.223.1.7",
        "Accept-Language": "so-SO",
        "User-Agent": "mine",
        "Referer": "https://mine.example/",
    }
    open_page(shops, host, "/new", **secret)
    asked = store.sent[-1]
    assert asked["path"] == "/new"
    assert set(asked["headers"]) <= {"accept", "x-store-address"}
    assert "mine" not in str(asked["headers"]) and "so-SO" not in str(asked["headers"])


def test_what_changes_a_page_belongs_to_its_key(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    """A part of a page for the store's own program must never be shown as the whole page."""
    now[0] += 60
    for headers in ({}, {"RSC": "1"}, {"RSC": "1", "Next-Url": "/a"}, {"Accept": "text/html"}):
        before = len(store.sent)
        assert open_page(shops, host, "/x", **headers).status_code == 200
        assert len(store.sent) == before + 1, headers
        open_page(shops, host, "/x", **headers)
        assert len(store.sent) == before + 1, headers


def test_the_question_in_an_address_belongs_to_the_key(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float]
) -> None:
    """Otherwise everybody would see the results of the first search."""
    now[0] += 60
    for question in ("?q=honey", "?q=wax", "?q=honey%3F", ""):
        open_page(shops, host, f"/search{question}")
        assert store.sent[-1]["path"] == f"/search{question}"


@pytest.mark.parametrize(
    "header", ["X-Forwarded-Host", "X-Store-Address", "X-Original-URL", "X-Evil"]
)
def test_a_made_up_header_changes_nothing_for_others(
    hosted: Shop, shops: TestClient, store: FakeStore, host: str, now: list[float], header: str
) -> None:
    now[0] += 60
    open_page(shops, host, "/y", **{header: "evil.example"})
    assert "evil.example" not in str(store.sent[-1])
    before = len(store.sent)
    open_page(shops, host, "/y")
    assert len(store.sent) == before


def test_our_own_pages_are_never_kept(
    hosted: Shop,
    shops: TestClient,
    host: str,
    now: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cart, ordering, and private pages do not even come near."""
    now[0] += 60
    keys: list[Any] = []
    real = Kept.get

    async def noted(self: Kept, store_id: Any, key: Any, *rest: Any) -> Any:
        keys.append(key)
        return await real(self, store_id, key, *rest)

    monkeypatch.setattr(Kept, "get", noted)
    for path in ("/shop-api/cart", "/-/order", "/-/info", "/-/orders", "/checkout"):
        shops.get(path, headers={"Host": host}, follow_redirects=False)
    assert not [key for key in keys if "/-/" in str(key) or "/shop-api" in str(key)]


def test_only_the_address_and_known_words_are_passed_on() -> None:
    given = {"accept": "text/html,*/*;q=0.8", "accept-language": "so", "rsc": "1", "cookie": "a"}
    assert asked_of(given) == {"accept": "text/html", "rsc": "1"}
    assert asked_of({"accept": "image/avif"}) == {"accept": "*/*"}
