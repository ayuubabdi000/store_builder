"""The pages of a store that Store Builder answers itself, and reports (FR-323 to FR-326)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import TrustData
from store_builder.deployments.gateway import create_shops
from store_builder.operator.command import Refused, block, people, reports, unblock
from tests.fakes.sandbox import FakeStore, page
from tests.filled import Owner, Store, new_owner
from tests.integration.test_deleting import pass_time

BASE = "shops.localhost:8003"
CONTACT = {
    "name": "Amina <script>alert(1)</script>",
    "email": "shop@example.com",
    "phone": "+252612345678",
    "whatsapp": True,
}


@pytest.fixture
def owner(app: FastAPI, client: TestClient) -> Owner:
    return new_owner(app, client, "amina@example.com")


@pytest.fixture
def honey(owner: Owner) -> Store:
    store = owner.add_store("Honey")
    assert owner.client.put(f"{store.path}/contact", json=CONTACT).status_code == 200
    return store


@pytest.fixture
def web(app: FastAPI) -> Iterator[TestClient]:
    app.state.settings.languages = "en,so"
    box = FakeStore(lambda _: page("<html><body><p>Hello</p></body></html>"))
    with TestClient(create_shops(app.state.settings, box, pause=0.02)) as running:
        yield running


def get(web: TestClient, store: Store, path: str, **headers: str) -> Any:
    return web.get(path, headers={"Host": f"{store.address}.{BASE}", **headers})


def send(
    web: TestClient, store: Store, origin: str | None = None, visitor: str = "", **form: str
) -> Any:
    host = f"{store.address}.{BASE}"
    body = {"reason": "fraud", "text": "They took my money.", **form}
    headers = {"Host": host, "Origin": origin or f"http://{host}"}
    if visitor:
        headers["X-Forwarded-For"] = visitor
    return web.post("/-/report", data=body, headers=headers)


def saved(owner: Owner) -> list[dict]:
    async def read() -> list[dict]:
        return await owner.db["reports"].find().sort("created_at", 1).to_list()

    return owner.call(read)


def test_who_is_behind_a_store(web: TestClient, owner: Owner, honey: Store) -> None:
    answer = get(web, honey, "/-/contact")
    assert answer.status_code == 200
    text = answer.text
    assert "Amina &lt;script&gt;" in text and "<script" not in text
    assert "mailto:shop@example.com" in text and "https://wa.me/252612345678" in text
    assert "Store Builder takes no part" in text
    assert "script-src" not in answer.headers["content-security-policy"]
    assert "default-src 'none'" in answer.headers["content-security-policy"]
    # Without a number there is none, and no word about it.
    owner.client.put(
        f"{honey.path}/contact", json={**CONTACT, "phone": "", "whatsapp": False, "name": "Amina"}
    )
    text = get(web, honey, "/-/contact").text
    assert "wa.me" not in text and "+252" not in text


def test_a_store_without_a_contact_says_so(web: TestClient, owner: Owner) -> None:
    text = get(web, owner.add_store("Old"), "/-/contact").text
    assert "has not said yet" in text


def test_two_languages(web: TestClient, honey: Store, app: FastAPI) -> None:
    for name in ("contact", "report"):
        english, somali = get(web, honey, f"/-/{name}"), get(web, honey, f"/-/{name}?lang=so")
        assert '<html lang="en"' in english.text and '<html lang="so"' in somali.text
        assert "Soomaali" in english.text and "English" in somali.text
    app.state.settings.languages = "en"
    alone = get(web, honey, "/-/contact?lang=so").text
    assert '<html lang="en"' in alone and "Soomaali" not in alone


def test_the_privacy_page_waits_for_approval(web: TestClient, honey: Store, app: FastAPI) -> None:
    assert get(web, honey, "/-/privacy").status_code == 404
    assert "/-/privacy" not in get(web, honey, "/-/contact").text
    app.state.settings.terms_version = "2026-12-27"
    text = get(web, honey, "/-/privacy").text
    for word in ("30 days", "name", "email address", "Amina"):
        assert word in text


def test_our_pages_are_never_the_stores(web: TestClient, honey: Store) -> None:
    for path in ("/-/", "/-/admin", "/-/contact/x"):
        assert (
            get(web, honey, path).status_code == 404 and "Hello" not in get(web, honey, path).text
        )


def test_a_closed_store_shows_nothing(web: TestClient, owner: Owner, honey: Store) -> None:
    owner.post(f"{honey.path}/offline")
    assert "Amina" not in get(web, honey, "/-/contact").text
    assert send(web, honey).status_code == 404
    unknown = Store(honey.id, honey.workspace, "x", "unknown-store")
    assert get(web, unknown, "/-/contact").status_code == 404


def test_a_report(web: TestClient, owner: Owner, honey: Store) -> None:
    assert 'method="post"' in get(web, honey, "/-/report").text
    thanks = send(web, honey, email="shopper@example.com", text="<b>Bad</b>\n=1+1")
    assert thanks.status_code == 200 and "Thank you" in thanks.text
    [report] = saved(owner)
    assert report["on_store"] == honey.id and report["reason"] == "fraud"
    assert report["text"] == "<b>Bad</b>\n=1+1" and report["email"] == "shopper@example.com"
    assert report["state"] == "new"
    assert not owner.record(honey).get("closed_for")  # a report alone closes nothing
    # Its owner learns nothing of it.
    assert "shopper@example.com" not in owner.client.get(f"{honey.path}/orders").text


@pytest.mark.parametrize(
    "form",
    [{"reason": "x"}, {"text": ""}, {"text": "x" * 1001}, {"email": "nobody"}, {"more": "x"}],
)
def test_wrong_reports_are_explained(
    web: TestClient, owner: Owner, honey: Store, form: dict
) -> None:
    answer = send(web, honey, **form)
    assert answer.status_code == 422 and 'role="alert"' in answer.text
    assert saved(owner) == []


def test_only_the_store_itself_may_send(web: TestClient, owner: Owner, honey: Store) -> None:
    assert send(web, honey, origin="https://evil.example").status_code == 403
    host = f"{honey.address}.{BASE}"
    long = web.post(
        "/-/report", content=b"x" * 20_000,
        headers={"Host": host, "Origin": f"http://{host}",
                 "Content-Type": "application/x-www-form-urlencoded"},
    )  # fmt: skip
    assert long.status_code == 413 and saved(owner) == []


def test_nobody_can_flood(web: TestClient, owner: Owner, honey: Store) -> None:
    answers = [send(web, honey, text=f"Number {n}").status_code for n in range(12)]
    assert answers[0] == 200 and 429 in answers and len(saved(owner)) <= 10


def test_one_visitor_cannot_keep_others_from_reporting(
    web: TestClient, owner: Owner, honey: Store
) -> None:
    # The end of such an address changes all the time, so it does not make another person.
    loud = [send(web, honey, visitor=f"2606:4700:1:2::{n}").status_code for n in range(1, 9)]
    assert loud == [200] * 5 + [429] * 3
    assert send(web, honey, visitor="8.8.8.8").status_code == 200


def test_the_operator_reads_and_blocks(web: TestClient, owner: Owner, honey: Store) -> None:
    trust = TrustData(owner.db)
    assert owner.call(reports, trust) == "There are no new reports."
    send(web, honey, text="First")
    send(web, honey, text="Second \x1b[31m")
    listed = owner.call(reports, trust)
    assert honey.address in listed and "2 reports" in listed and "fraud" in listed
    assert "Second" in listed and "\x1b" not in listed
    owner.call(block, trust, honey.address)
    assert owner.record(honey)["closed_for"] == ["operator"]
    assert "This store is closed" in get(web, honey, "/").text
    assert owner.call(reports, trust) == "There are no new reports."
    assert [one["state"] for one in saved(owner)] == ["blocked", "blocked"]
    owner.call(unblock, trust, honey.address)
    assert owner.record(honey)["closed_for"] == []
    with pytest.raises(Refused):
        owner.call(block, trust, "unknown-store")


def test_who_is_affected_by_a_leak(owner: Owner, honey: Store, web: TestClient) -> None:
    trust = TrustData(owner.db)
    for listed in (owner.call(people, trust, honey.address), owner.call(people, trust, "all")):
        assert "amina@example.com" in listed and "asha@example.com" in listed
    with pytest.raises(Refused):
        owner.call(people, trust, "unknown-store")


def test_a_deleted_store_takes_its_reports_along(
    web: TestClient, owner: Owner, honey: Store
) -> None:
    send(web, honey)
    body = {"name": "Honey", "password": "a long test password"}
    owner.post(f"{honey.path}/deletion", body)
    pass_time(owner)
    assert saved(owner) == []


def test_a_question_about_a_product(web: TestClient, owner: Owner, honey: Store) -> None:
    async def prepare() -> None:
        change = {"$set": {"slug": "raw-honey", "name": "Raw honey & wax"}}
        await owner.db["products"].update_one({"store_id": honey.id}, change)

    def ask(product: str) -> str:
        host = {"Host": f"{honey.address}.{BASE}"}
        path = f"/-/ask?product={product}"
        answer = web.get(path, headers=host, follow_redirects=False)
        assert answer.status_code == 303
        return answer.headers["location"]

    owner.call(prepare)
    chat = ask("raw-honey")
    assert chat.startswith("https://wa.me/252612345678?text=Hello%2C")
    assert "Raw%20honey%20%26%20wax%0Ahttp%3A//honey-" in chat
    assert ask("unknown") == ask("") == "/-/contact"
    without = {**CONTACT, "whatsapp": False}
    assert owner.client.put(f"{honey.path}/contact", json=without).status_code == 200
    assert ask("raw-honey") == "/-/contact"
    assert get(web, honey, "/-/ask", Host=f"nobody.{BASE}").status_code == 404


def test_the_pages_speak_the_language_of_the_store(
    web: TestClient, owner: Owner, honey: Store
) -> None:
    async def somali() -> None:
        await owner.db["stores"].update_one({"_id": honey.id}, {"$set": {"language": "so"}})

    owner.call(somali)
    assert "Cidda leh dukaankan" in get(web, honey, "/-/contact").text
    assert "Who is behind this store" in get(web, honey, "/-/contact?lang=en").text
