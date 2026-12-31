"""What became of our emails (013, story 4, FR-1220 to FR-1224)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.core.database import AccessData, SilentData
from store_builder.health.status import PARTS
from store_builder.mail.lettr import LettrMail
from store_builder.mail.reports import MOST_BYTES
from tests.fakes.lettr import KEY, FakeLettr, says
from tests.filled import PASSWORD, Owner, new_owner
from tests.integration.test_operator import OP, boss, inside, secret
from tests.integration.test_orders import Shopper, gateway, products, shopper, store
from tests.integration.test_status import KEY as WATCH_KEY
from tests.letters import Mailbox
from tests.real import go_real, order_now
from tests.shop import API, Shop

WAY, WORD = "/hooks/lettr", "p" * 40
ME = "amina@example.com"


@pytest.fixture
def lettr() -> FakeLettr:
    return FakeLettr()


@pytest.fixture
def post(app: FastAPI, client: TestClient, lettr: FakeLettr, tmp_path: Path) -> Mailbox:
    """Our worker, with an invented Lettr."""
    settings = app.state.settings
    settings.mail_provider = "lettr"
    settings.mail_reports_password = SecretStr(WORD)
    settings.mail_per_day = settings.mail_per_month = 0
    box = Mailbox(app, client, tmp_path)
    box.mail = LettrMail(KEY, "Store Builder <hello@store.example>", lettr)
    return box


@pytest.fixture
def owner(app: FastAPI, client: TestClient, post: Mailbox) -> Owner:
    person = new_owner(app, client, ME)
    post.deliver()  # the link that confirms the address
    return person


def event(lettr: FakeLettr, kind: str, at: int = -1, **more: Any) -> dict[str, Any]:
    sent = lettr.asked[at]
    about = {"type": kind, "rcpt_to": sent["to"][0], "rcpt_meta": sent["metadata"], **more}
    return {"msys": {"message_event": {"event_id": uuid4().hex, **about}}}


def report(client: TestClient, *events: Any, word: str = WORD, name: str = "lettr") -> int:
    return client.post(WAY, json=list(events), auth=(name, word)).status_code


def numbers(post: Mailbox) -> dict[str, int]:
    async def read() -> dict[str, int]:
        total: dict[str, int] = {}
        for one in await post.db["mail_days"].find().to_list():
            for what in ("sent", "arrived", "bounced", "spam", "failed"):
                total[what] = total.get(what, 0) + one.get(what, 0)
        return {what: number for what, number in total.items() if number}

    return dict(post.call(read))


def silent(post: Mailbox, email: str = ME) -> str | None:
    found = post.call(SilentData(post.db).about, email)
    return found["reason"] if found else None


def test_who_may_report(client: TestClient, app: FastAPI, owner: Owner, lettr: FakeLettr) -> None:
    good = event(lettr, "delivery")
    assert report(client, good, word="q" * 40) == report(client, good, name="other") == 401
    assert client.post(WAY, json=[good]).status_code == 401
    for wrong in ("Basic", "Basic %%%", f"Bearer {WORD}", "Basic " + "a" * 5000):
        assert client.post(WAY, json=[], headers={"Authorization": wrong}).status_code == 401
    assert client.get(WAY).status_code == 405
    app.state.settings.mail_reports_password = SecretStr("")
    assert report(client, good, word="") == 404
    app.state.settings.mail_provider = "off"
    assert report(client, good) == 404


def test_strange_reports_do_no_harm(
    client: TestClient, post: Mailbox, owner: Owner, lettr: FakeLettr
) -> None:
    before = numbers(post)
    other = event(lettr, "bounce", bounce_class="10", rcpt_meta={"message": str(uuid4())})
    elsewhere = event(lettr, "bounce", bounce_class="10", rcpt_to="victim@example.com")
    strange: list[Any] = [
        1, None, {}, {"msys": 3}, {"msys": {"x": 1}},
        {"msys": {"message_event": {"type": "bounce"}}},
        event(lettr, "bounce", bounce_class="10", rcpt_meta={"message": {"$ne": 1}}),
        event(lettr, "bounce", bounce_class="10", rcpt_to={"$ne": 1}),
        event(lettr, "open"), event(lettr, "policy_rejection"), other, elsewhere,
    ]  # fmt: skip
    assert report(client, *strange) == 200 == report(client)  # Lettr also tries an empty list
    assert numbers(post) == before
    assert silent(post) is None and silent(post, "victim@example.com") is None
    assert client.post(WAY, content=b"{", auth=("lettr", WORD)).status_code == 400
    assert client.post(WAY, json={"a": 1}, auth=("lettr", WORD)).status_code == 400
    large = b"[" + b" " * MOST_BYTES + b"]"
    assert client.post(WAY, content=large, auth=("lettr", WORD)).status_code == 413


def test_each_report_counts_once(
    client: TestClient, post: Mailbox, owner: Owner, lettr: FakeLettr
) -> None:
    assert numbers(post) == {"sent": 1}
    arrived = event(lettr, "delivery")
    for _ in range(3):  # Lettr sends up to 7 times
        assert report(client, arrived, arrived) == 200
    assert numbers(post) == {"sent": 1, "arrived": 1}
    report(client, event(lettr, "spam_complaint"))
    assert numbers(post) == {"sent": 1, "arrived": 1, "spam": 1}
    assert silent(post) is None  # an important email still goes there


@pytest.mark.parametrize(
    ("bounce", "reason"), [("10", "no_mailbox"), ("30", "no_mailbox"), ("25", "blocked")]
)
def test_an_address_that_does_not_work(
    client: TestClient, post: Mailbox, owner: Owner, lettr: FakeLettr, bounce: str, reason: str
) -> None:
    report(client, event(lettr, "bounce", bounce_class=bounce))
    assert silent(post) == reason and silent(post, " AMINA@example.com") == reason
    assert numbers(post) == {"sent": 1, "bounced": 1}

    async def kept() -> str:
        return repr(await post.db["silent_addresses"].find().to_list())

    assert "amina" not in post.call(kept)  # only a fingerprint
    # Nothing more goes there, and the person is told on each page.
    asked = len(lettr.asked)
    post.call(AccessData(post.db).tell, "plan_ends", ME, owner.id)
    post.deliver()
    assert len(lettr.asked) == asked and numbers(post)["failed"] == 1
    assert owner.client.get(f"{API}/notes").json()["address_silent"] is True
    assert owner.client.get(f"{API}/account").json()["silent"] is True


@pytest.mark.parametrize("bounce", ["20", "22", "40", "70"])
def test_a_full_mailbox_is_no_wrong_address(
    client: TestClient, post: Mailbox, owner: Owner, lettr: FakeLettr, bounce: str
) -> None:
    report(client, event(lettr, "bounce", bounce_class=bounce))
    assert silent(post) is None and numbers(post) == {"sent": 1}
    report(client, event(lettr, "delivery"))  # Lettr tried again by itself
    assert numbers(post) == {"sent": 1, "arrived": 1}


def test_an_address_that_lettr_refuses_at_once(
    post: Mailbox, owner: Owner, lettr: FakeLettr
) -> None:
    lettr.next = [says(422, "validation_error", {"to.0": ["not valid"]})]
    post.call(AccessData(post.db).tell, "plan_ends", ME, owner.id)
    post.deliver()
    assert silent(post) == "refused"


def test_correcting_the_address(
    client: TestClient, post: Mailbox, owner: Owner, lettr: FakeLettr
) -> None:
    report(client, event(lettr, "bounce", bounce_class="10"))
    body = {"email": "amina2@example.com", "password": PASSWORD}
    assert owner.post(f"{API}/account/email", body).status_code == 202
    post.deliver()
    [word] = [one for one in lettr.asked[-1]["text"].split() if "/link#" in one]
    used = owner.post(f"{API}/auth/links", {"key": word.partition("#")[2]})
    assert used.status_code == 200
    assert owner.client.get(f"{API}/notes").json()["address_silent"] is False


def test_the_same_address_works_again(
    client: TestClient, post: Mailbox, inside: Owner, owner: Owner, lettr: FakeLettr
) -> None:
    """Lettr has no way to lift its block, so the operator has to write to it (R7)."""
    at = [one["to"][0] for one in lettr.asked].index(ME)
    report(client, event(lettr, "bounce", at, bounce_class="10"))
    assert inside.client.get(f"{OP}/mail").json()["still_blocked"] == []
    assert owner.post(f"{API}/account/address-works").status_code == 204
    assert silent(post) is None
    post.call(AccessData(post.db).tell, "plan_ends", ME, owner.id)
    post.deliver()
    report(client, event(lettr, "bounce", bounce_class="25"))  # it did not even try
    assert silent(post) == "blocked"
    [one] = inside.client.get(f"{OP}/mail").json()["still_blocked"]
    assert one == {"account_id": str(owner.id), "email": ME}
    for _ in range(3):
        last = owner.post(f"{API}/account/address-works")
    assert last.status_code == 429


def test_the_owner_calls_the_shopper(
    shop: Shop, shopper: Shopper, products: list[dict], post: Mailbox, lettr: FakeLettr
) -> None:
    go_real(shop)
    order_now(shop, shopper, products[0], email="shopper@example.com")
    post.deliver()
    assert shop.client.get(f"{shop.path}/orders/1").json()["mail_silent"] is False
    at = [one["to"][0] for one in lettr.asked].index("shopper@example.com")
    assert report(shop.client, event(lettr, "bounce", at, bounce_class="10")) == 200
    assert shop.client.get(f"{shop.path}/orders/1").json()["mail_silent"] is True


def test_what_the_operator_sees(
    app: FastAPI, client: TestClient, post: Mailbox, inside: Owner, owner: Owner, lettr: FakeLettr
) -> None:
    app.state.settings.mail_per_day, app.state.settings.mail_per_month = 100, 3000
    report(client, event(lettr, "delivery"))
    seen = inside.client.get(f"{OP}/mail")
    body = seen.json()
    assert body["service"] == "lettr" and body["reports"] is True and body["waiting"] == 0
    sent = sum(one["sent"] for one in body["kinds"])
    assert body["day"] == {"used": sent, "limit": 100} and body["month"]["used"] == sent
    assert sum(one["arrived"] for one in body["kinds"]) == 1
    assert "amina" not in seen.text and str(owner.id) not in seen.text
    assert owner.client.get(f"{OP}/mail").status_code == 404


def test_a_warning_at_80_percent(
    app: FastAPI, client: TestClient, post: Mailbox, boss: Owner, lettr: FakeLettr
) -> None:
    post.deliver()

    async def fresh() -> None:
        await post.db["mail_days"].delete_many({})

    post.call(fresh)
    settings = app.state.settings
    settings.mail_per_day, settings.watch_key = 10, SecretStr(WATCH_KEY)
    person = new_owner(app, client, "busy@example.com")

    def warnings() -> int:
        return [one["tag"] for one in lettr.asked].count("amount_low")

    for number in range(12):
        post.call(AccessData(post.db).tell, "password_changed", "busy@example.com", person.id)
        post.deliver()
        used = numbers(post)["sent"]
        assert warnings() == (used >= 8), number
    assert lettr.asked[8]["to"] != [ME]
    parts = client.get("/status", headers={"X-Watch-Key": WATCH_KEY}).json()["parts"]
    assert "mail_amount" in parts and "mail_silent" not in parts


def test_many_that_come_back(app: FastAPI, client: TestClient, post: Mailbox) -> None:
    app.state.settings.watch_key = SecretStr(WATCH_KEY)
    now = datetime.now(UTC)
    mail = app.state.mail

    async def day(sent: int, bounced: int) -> None:
        await post.db["mail_days"].delete_many({})
        for what, times in (("sent", sent), ("bounced", bounced)):
            for _ in range(times):
                await mail.count("confirm", what, now)

    for sent, bounced, wrong in ((19, 19, False), (20, 1, False), (20, 2, True)):
        post.call(day, sent, bounced)
        assert post.call(mail.many_bounce, now) is wrong
    assert {"mail_setting", "mail_amount", "mail_silent"} <= PARTS.keys()
