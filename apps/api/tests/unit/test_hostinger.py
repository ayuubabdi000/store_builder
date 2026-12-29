"""What we use of Hostinger, and each way in which it can fail (010, FR-912, NFR-901, NFR-904).

Written from the official description 11.2.0. Nothing here has a key,
reaches the internet, or can buy anything.
"""

import ast
import inspect
import json
import logging
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from store_builder.hosting import hostinger
from store_builder.hosting.base import (
    ProviderAway,
    ProviderRefused,
    Purchase,
    Unclear,
)
from store_builder.hosting.hostinger import Hostinger
from tests.fakes.hostinger import (
    ACTION,
    CATALOG,
    CENTER,
    FIREWALL,
    ITEM,
    MACHINE,
    ORDER,
    PRICE,
    RULE,
    SCRIPT,
    SUBSCRIPTION,
    TEMPLATE,
    TOKEN,
    WAITS,
    FakeHostinger,
    paged,
)

VPS, BILLING = "/api/vps/v1", "/api/billing/v1"
WANTED = Purchase(
    item_id=ITEM, template_id=1130, data_center_id=19, hostname="sb-0123456789ab", script_id=325
)
SETUP = {
    "template_id": 1130, "data_center_id": 19, "hostname": "sb-0123456789ab",
    "post_install_script_id": 325, "enable_backups": False, "install_monarx": False,
}  # fmt: skip
SUB = "Azz353Uhl1xC54pR0"
MAIN = "203.0.113.7"
# Everything that the adapter can do. None can delete, stop, or recreate a server.
ALLOWED = {
    ("GET", rf"{BILLING}/catalog"),
    ("GET", rf"{BILLING}/subscriptions"),
    ("POST", rf"{BILLING}/subscriptions/[\w-]+/renew"),
    ("DELETE", rf"{BILLING}/subscriptions/[\w-]+/auto-renewal/disable"),
    ("GET", rf"{VPS}/data-centers"),
    ("GET", rf"{VPS}/templates"),
    ("GET", rf"{VPS}/virtual-machines"),
    ("GET", rf"{VPS}/virtual-machines/\d+"),
    ("POST", rf"{VPS}/virtual-machines"),
    ("POST", rf"{VPS}/virtual-machines/\d+/setup"),
    ("GET", rf"{VPS}/post-install-scripts"),
    ("POST", rf"{VPS}/post-install-scripts"),
    ("DELETE", rf"{VPS}/post-install-scripts/\d+"),
    ("GET", rf"{VPS}/firewall"),
    ("POST", rf"{VPS}/firewall"),
    ("POST", rf"{VPS}/firewall/\d+/rules"),
    ("POST", rf"{VPS}/firewall/\d+/activate/\d+"),
}
Ask = Callable[[Hostinger], Awaitable[Any]]
READS: dict[str, Ask] = {
    "offers": lambda one: one.offers(),
    "data_centers": lambda one: one.data_centers(),
    "templates": lambda one: one.templates(),
    "servers": lambda one: one.servers(),
    "server": lambda one: one.server(17923),
    "subscriptions": lambda one: one.subscriptions(),
}
MONEY: dict[str, Ask] = {
    "buy": lambda one: one.buy(WANTED),
    "renew": lambda one: one.renew(SUB),
}
REST: dict[str, Ask] = {
    "stop_renewing": lambda one: one.stop_renewing(SUB),
    "add_script": lambda one: one.add_script("sb-0123456789ab", "#!/bin/bash"),
    "drop_script": lambda one: one.drop_script("sb-0123456789ab"),
    "close_doors": lambda one: one.close_doors(17923, MAIN),
    "set_up": lambda one: one.set_up(17923, WANTED),
}


def service(*answers: Any) -> tuple[Hostinger, FakeHostinger]:
    fake = FakeHostinger(*answers)
    return Hostinger(TOKEN, fake.transport), fake


def sent(request: httpx.Request) -> Any:
    return json.loads(request.content)


# Reading


async def test_the_offers() -> None:
    year = {**PRICE, "id": "example-kvm2-usd-1y", "price": 15_588, "period": 1}
    one, fake = service([{**CATALOG, "prices": [PRICE, {**year, "period_unit": "year"}]}])
    month, twelve = await one.offers()
    [asked] = fake.asked
    assert str(asked.url) == f"https://developers.hostinger.com{BILLING}/catalog?category=VPS"
    assert asked.headers["authorization"] == f"Bearer {TOKEN}"
    # The later price is the one that counts (FR-910). Both are cents without taxes.
    assert (month.item_id, month.price, month.first_price, month.months) == (ITEM, 1799, 899, 1)
    assert twelve.months == 12


async def test_what_is_no_offer_for_us() -> None:
    """Another currency, days, weeks, and something else than a server."""
    prices = [
        {**PRICE, "currency": "EUR"}, {**PRICE, "period_unit": "day"},
        {**PRICE, "period_unit": "week"}, {**PRICE, "period_unit": "none"}, PRICE,
    ]  # fmt: skip
    one, _ = service([{**CATALOG, "prices": prices}, {**CATALOG, "category": "DOMAIN"}])
    assert [offer.item_id for offer in await one.offers()] == [ITEM]


@pytest.mark.parametrize("metadata", [None, {}, {"field": "value"}, []])
async def test_a_size_that_is_not_named_is_never_guessed(metadata: Any) -> None:
    """The description promises nothing about what is in `metadata`."""
    one, _ = service([{**CATALOG, "metadata": metadata}])
    [offer] = await one.offers()
    assert (offer.memory_mb, offer.disk_mb, offer.cpus) == (None, None, None)


async def test_places_and_systems() -> None:
    """For people who choose. Each name may be missing, and the number never is."""
    unnamed = {**CENTER, "id": 5, "city": None, "location": None}
    one, fake = service(
        [CENTER, unnamed, {**unnamed, "id": 6, "name": None}], [TEMPLATE], [{"name": "x"}]
    )
    assert await one.data_centers() == {19: "Inventedam (nl)", 5: "xyz", 6: "Place 6"}
    assert await one.templates() == {1130: "Ubuntu"}
    assert fake.calls == [("GET", f"{VPS}/data-centers"), ("GET", f"{VPS}/templates")]
    with pytest.raises(ProviderAway):
        await one.templates()


async def test_the_servers() -> None:
    fresh = {**MACHINE, "id": 5, "state": "initial", "ipv4": None, "subscription_id": None}
    one, fake = service([MACHINE, {**fresh, "data_center_id": None, "template": None}], MACHINE)
    first, second = await one.servers()
    assert (first.id, first.subscription_id, first.hostname) == (17923, SUB, "sb-0123456789ab")
    assert (first.state, first.address) == ("running", "203.0.113.20")
    assert (first.memory_mb, first.disk_mb, first.cpus) == (8192, 102400, 2)
    assert (second.state, second.address, second.subscription_id) == ("initial", None, None)
    assert await one.server(17923) == first
    assert fake.calls[1] == ("GET", f"{VPS}/virtual-machines/17923")


async def test_a_server_that_cannot_be_read_is_never_left_out() -> None:
    """Otherwise a server that was bought would look as if it were not there."""
    for change in ({"id": "17923"}, {"id": None}, {"hostname": None}, {"state": 5}, {"memory": -1}):
        one, _ = service([MACHINE, {**MACHINE, **change}])
        with pytest.raises(ProviderAway):
            await one.servers()


async def test_the_subscriptions() -> None:
    one, _ = service([SUBSCRIPTION, {**SUBSCRIPTION, "id": "x2", "expires_at": None}])
    first, second = await one.subscriptions()
    assert (first.id, first.status, first.renews_itself) == (SUB, "active", True)
    assert first.ends == datetime(2027, 1, 29, 11, 54, 22, tzinfo=UTC)
    assert (first.renewal_price, first.currency, second.ends) == (1799, "USD", None)


# Buying


async def test_buying_says_exactly_this() -> None:
    one, fake = service({"order": ORDER, "virtual_machine": MACHINE})
    done = await one.buy(WANTED)
    [asked] = fake.asked
    assert (asked.method, asked.url.path) == ("POST", f"{VPS}/virtual-machines")
    # No coupon, no other way to pay than the owner's usual one, no password that we would know,
    # and no weekly backups, which are on if nothing is said.
    assert sent(asked) == {"item_id": ITEM, "setup": SETUP}
    assert (done.state, done.order_id, done.subscription_id) == ("done", 2957086, SUB)
    assert done.total == 1088 and done.machine and done.machine.id == 17923


async def test_a_payment_that_is_on_its_way() -> None:
    """202: paid later, and not set up."""
    for subscription in (SUB, None):
        one, _ = service(httpx.Response(202, json={**WAITS, "subscription_id": subscription}))
        done = await one.buy(WANTED)
        assert (done.state, done.subscription_id) == ("paying", subscription)
        assert done.machine is None and done.total is None


@pytest.mark.parametrize(
    "status", ["pending", "processing", "payment_initiated", "awaiting_payment"]
)
async def test_an_order_that_is_not_complete_was_not_refused(status: str) -> None:
    one, _ = service({"order": {**ORDER, "status": status}, "virtual_machine": MACHINE})
    assert (await one.buy(WANTED)).state == "done"


@pytest.mark.parametrize("status", ["failed", "refunded", "cancelled", "fraud_refund"])
async def test_an_order_that_failed(status: str) -> None:
    one, _ = service({"order": {**ORDER, "status": status}, "virtual_machine": MACHINE})
    with pytest.raises(ProviderRefused):
        await one.buy(WANTED)
    one, _ = service({**ORDER, "status": status})
    with pytest.raises(ProviderRefused):
        await one.renew(SUB)


async def test_renewing() -> None:
    one, fake = service(ORDER, httpx.Response(202, json=WAITS))
    done = await one.renew(SUB)
    assert (done.state, done.total, done.machine) == ("done", 1088, None)
    assert fake.calls == [("POST", f"{BILLING}/subscriptions/{SUB}/renew")]
    assert not fake.asked[0].content or sent(fake.asked[0]) == {}
    assert (await one.renew(SUB)).state == "paying"


# Each way to fail when money is spent

NOT_KNOWN = [
    httpx.ConnectTimeout("slow"), httpx.ReadTimeout("slow"), httpx.ConnectError("no way"),
    httpx.RemoteProtocolError("cut off"), httpx.Response(500, json={"message": "Error"}),
    httpx.Response(502), httpx.Response(503, headers={"Retry-After": "5"}), httpx.Response(504),
    httpx.Response(400), httpx.Response(403), httpx.Response(404), httpx.Response(409),
    httpx.Response(302, headers={"Location": "https://evil.test"}), httpx.Response(204),
    httpx.Response(200, text="<html>"), httpx.Response(200, json=[]),
    httpx.Response(200, json={}), httpx.Response(202, json={}), httpx.Response(202, text=""),
]  # fmt: skip


@pytest.mark.parametrize("answer", NOT_KNOWN, ids=lambda one: repr(one)[:40])
@pytest.mark.parametrize("what", MONEY)
async def test_what_is_not_known_is_never_sent_again(what: str, answer: Any) -> None:
    """Perhaps it was bought. So it is looked up, and the adapter asks only once (FR-912)."""
    one, fake = service(answer)
    with pytest.raises(Unclear):
        await MONEY[what](one)
    assert len(fake.asked) == 1


async def test_a_purchase_that_makes_no_sense_is_not_known() -> None:
    good = {"order": ORDER, "virtual_machine": MACHINE}
    for wrong in (
        {"order": ORDER}, {"virtual_machine": MACHINE}, {**good, "virtual_machine": None},
        {**good, "virtual_machine": {**MACHINE, "id": "1"}},
        {**good, "order": {**ORDER, "status": "a new word"}},
        {**good, "order": {**ORDER, "total": "10.88"}}, {**good, "order": {**ORDER, "total": -1}},
        {**good, "order": {**ORDER, "currency": "EUR"}},
    ):  # fmt: skip
        one, _ = service(wrong)
        with pytest.raises(Unclear):
            await one.buy(WANTED)


@pytest.mark.parametrize("what", MONEY)
@pytest.mark.parametrize("status", [401, 422])
async def test_a_clear_no(what: str, status: int) -> None:
    body = {"message": "The name field is required.", "errors": {"item_id": ["x"]}}
    one, fake = service(httpx.Response(status, json=body))
    with pytest.raises(ProviderRefused):
        await MONEY[what](one)
    assert len(fake.asked) == 1


@pytest.mark.parametrize("what", MONEY)
async def test_too_many_requests_were_not_processed(what: str) -> None:
    """The only answer after which the same order may be sent again."""
    for given, after in (("42", 42), ("9999", 300), ("soon", 60), (None, 60), ("-5", 60)):
        headers = {"Retry-After": given} if given else {}
        one, fake = service(httpx.Response(429, headers=headers))
        with pytest.raises(ProviderAway) as away:
            await MONEY[what](one)
        assert away.value.after == after and len(fake.asked) == 1


def test_not_known_is_no_kind_of_away_or_no() -> None:
    """So nobody who repeats what is away can repeat a purchase by mistake."""
    assert not issubclass(Unclear, ProviderAway | ProviderRefused)
    assert not issubclass(ProviderAway, Unclear) and not issubclass(ProviderRefused, Unclear)


# Failing when no money is spent


@pytest.mark.parametrize("what", READS)
async def test_reading_can_fail(what: str) -> None:
    for answer in (
        httpx.ReadTimeout("slow"), httpx.ConnectError("no"), httpx.Response(429),
        httpx.Response(500), httpx.Response(503), httpx.Response(200, text="<html>"),
        httpx.Response(200, json="x"),
        httpx.Response(302, headers={"Location": "https://evil.test"}),
    ):  # fmt: skip
        one, fake = service(answer)
        with pytest.raises(ProviderAway):
            await READS[what](one)
        assert len(fake.asked) == 1
    one, _ = service(httpx.Response(401, json={"message": "Unauthenticated"}))
    with pytest.raises(ProviderRefused):  # the key is wrong, or has ended
        await READS[what](one)


# Setting up


async def test_set_up_only_what_is_new() -> None:
    fresh = {**MACHINE, "state": "initial"}
    one, fake = service(fresh, {**MACHINE, "state": "creating"})
    await one.set_up(17923, WANTED)
    path = f"{VPS}/virtual-machines/17923"
    assert fake.calls == [("GET", path), ("POST", f"{path}/setup")]
    assert sent(fake.asked[1]) == SETUP


@pytest.mark.parametrize("state", ["running", "creating", "stopped", "error", "a new word"])
async def test_a_server_that_is_set_up_is_left_alone(state: str) -> None:
    one, fake = service({**MACHINE, "state": state})
    with pytest.raises(ProviderRefused):
        await one.set_up(17923, WANTED)
    assert [method for method, _ in fake.calls] == ["GET"]


async def test_it_does_not_renew_itself() -> None:
    one, fake = service({**SUBSCRIPTION, "is_auto_renewed": False}, SUBSCRIPTION)
    await one.stop_renewing(SUB)
    assert fake.calls == [("DELETE", f"{BILLING}/subscriptions/{SUB}/auto-renewal/disable")]
    with pytest.raises(ProviderAway):  # it says that it still would
        await one.stop_renewing(SUB)


# The script


async def test_a_script_is_added_once() -> None:
    one, fake = service(paged(), SCRIPT)
    assert await one.add_script("sb-0123456789ab", "#!/bin/bash") == 325
    assert sent(fake.asked[1]) == {"name": "sb-0123456789ab", "content": "#!/bin/bash"}
    one, fake = service(paged({**SCRIPT, "name": "other", "id": 1}, SCRIPT))
    assert await one.add_script("sb-0123456789ab", "#!/bin/bash") == 325  # it is there already
    assert [method for method, _ in fake.calls] == ["GET"]


async def test_a_script_with_our_name_and_another_text() -> None:
    """Not ours, or an old one. A server must not start with it."""
    one, fake = service(paged({**SCRIPT, "content": "#!/bin/bash\nreboot"}))
    with pytest.raises(ProviderRefused):
        await one.add_script("sb-0123456789ab", "#!/bin/bash")
    assert len(fake.asked) == 1


async def test_a_name_on_a_later_page_is_found() -> None:
    other = {**SCRIPT, "name": "other", "id": 1}
    one, fake = service(
        paged(other, other, per_page=2, total=3), paged(SCRIPT, page=2, per_page=2, total=3)
    )
    assert await one.add_script("sb-0123456789ab", "#!/bin/bash") == 325
    assert [dict(asked.url.params).get("page", "1") for asked in fake.asked] == ["1", "2"]


@pytest.mark.parametrize("change", [{"name": None}, {"content": None}, {"id": "325"}, {"id": -1}])
async def test_a_script_that_cannot_be_read(change: dict[str, Any]) -> None:
    for wrong in (paged({**SCRIPT, **change}), paged("x"), {"data": [SCRIPT]}, {"meta": {}}):
        one, fake = service(wrong)
        with pytest.raises(ProviderAway):
            await one.add_script("sb-0123456789ab", "#!/bin/bash")
        assert len(fake.asked) == 1  # nothing is added on top of what is not understood
    missing = {name: value for name, value in SCRIPT.items() if name not in change}
    one, _ = service(paged(missing))
    with pytest.raises(ProviderAway):
        await one.add_script("sb-0123456789ab", "#!/bin/bash")


async def test_a_list_that_never_ends() -> None:
    one, fake = service(paged(total=5))
    with pytest.raises(ProviderAway):
        await one.add_script("sb-0123456789ab", "#!/bin/bash")
    assert len(fake.asked) == 1


async def test_a_script_that_is_too_long() -> None:
    one, fake = service()
    with pytest.raises(ProviderRefused):
        await one.add_script("sb-0123456789ab", "x" * 48_001)
    assert not fake.asked


async def test_dropping_a_script_is_safe_to_repeat() -> None:
    """By its name, whatever is in it. Somebody else may have been faster by a moment."""
    other = {**SCRIPT, "name": "other", "id": 1}
    changed = {**SCRIPT, "content": "another version"}
    gone = httpx.Response(404)
    one, fake = service(paged(other, changed), {"message": "x"}, paged(SCRIPT), gone, paged(other))
    for _ in range(3):
        await one.drop_script("sb-0123456789ab")
    delete = ("DELETE", f"{VPS}/post-install-scripts/325")
    assert [call for call in fake.calls if call[0] == "DELETE"] == [delete, delete]


# The firewall


async def test_the_firewall_is_complete_before_it_is_used() -> None:
    """A new one drops everything. A rule that comes later would need another step."""
    one, fake = service(paged(), {**FIREWALL, "rules": []}, RULE, ACTION)
    await one.close_doors(17923, MAIN)
    path = f"{VPS}/firewall"
    assert fake.calls == [
        ("GET", path), ("POST", path), ("POST", f"{path}/65224/rules"),
        ("POST", f"{path}/65224/activate/17923"),
    ]  # fmt: skip
    assert sent(fake.asked[1]) == {"name": "store-builder"}
    # Only the main server, and only the Runner's port. No SSH.
    rule = {"protocol": "TCP", "port": "8443", "source": "custom", "source_detail": MAIN}
    assert sent(fake.asked[2]) == rule


async def test_the_same_firewall_for_every_server() -> None:
    one, fake = service(paged(FIREWALL), ACTION)
    await one.close_doors(5, MAIN)
    assert fake.calls[1] == ("POST", f"{VPS}/firewall/65224/activate/5")
    one, fake = service(paged({**FIREWALL, "rules": []}), RULE, ACTION)  # it stopped halfway
    await one.close_doors(5, MAIN)
    assert len(fake.asked) == 3


async def test_a_firewall_with_other_doors_is_not_used() -> None:
    ssh = {**RULE, "protocol": "SSH", "port": "22", "source": "any", "source_detail": "any"}
    for rules in ([ssh], [RULE, ssh], [{**RULE, "source_detail": "198.51.100.1"}]):
        one, fake = service(paged({**FIREWALL, "rules": rules}))
        with pytest.raises(ProviderRefused):
            await one.close_doors(17923, MAIN)
        assert len(fake.asked) == 1


async def test_a_firewall_that_cannot_be_read() -> None:
    for change in ({"rules": None}, {"rules": ["x"]}, {"rules": {}}, {"name": 5}, {"id": None}):
        one, fake = service(paged({**FIREWALL, **change}))
        with pytest.raises(ProviderAway):
            await one.close_doors(17923, MAIN)
        assert len(fake.asked) == 1


async def test_a_firewall_that_did_not_start() -> None:
    for state in ("error", "cancelled", "a new word"):
        one, _ = service(paged(FIREWALL), {**ACTION, "state": state})
        with pytest.raises(ProviderAway):
            await one.close_doors(17923, MAIN)


# The key, and what may be called at all


async def everything() -> list[httpx.Request]:
    """Each thing that the adapter can do, once."""
    one, fake = service(
        [CATALOG], [CENTER], [TEMPLATE], [MACHINE], MACHINE, [SUBSCRIPTION],
        {"order": ORDER, "virtual_machine": MACHINE}, ORDER,
        {**SUBSCRIPTION, "is_auto_renewed": False}, paged(), SCRIPT,
        paged(SCRIPT), {"message": "x"},
        paged(), {**FIREWALL, "rules": []}, RULE, ACTION, {**MACHINE, "state": "initial"}, MACHINE,
    )  # fmt: skip
    for ask in (*READS.values(), *MONEY.values(), *REST.values()):
        await ask(one)
    assert not fake.answers
    return fake.asked


async def test_nothing_else_is_ever_called() -> None:
    used = set()
    for asked in await everything():
        path = asked.url.path
        [match] = [one for one in ALLOWED if one[0] == asked.method and re.fullmatch(one[1], path)]
        used.add(match)
        assert (asked.url.scheme, asked.url.host) == ("https", "developers.hostinger.com")
    assert used == ALLOWED


def test_there_is_nothing_else_to_call() -> None:
    """A new call has to be written into this test and the contract first."""
    public = {name for name, _ in inspect.getmembers(Hostinger, callable) if name[0] != "_"}
    assert public == {*READS, *MONEY, *REST, "close"}
    words = {
        node.value
        for node in ast.walk(ast.parse(inspect.getsource(hostinger)))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    for never in ("PUT", "PATCH", "recreate", "/stop", "/orders", "payment-methods", "restore"):
        assert not [one for one in words if never in one], never


async def test_the_key_goes_only_to_hostinger_and_into_no_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    for asked in await everything():
        assert asked.headers["authorization"] == f"Bearer {TOKEN}"
        assert TOKEN not in str(asked.url) and TOKEN.encode() not in asked.content
    one, fake = service(httpx.Response(302, headers={"Location": "https://evil.test"}))
    with pytest.raises(ProviderAway):
        await one.servers()
    assert len(fake.asked) == 1  # it does not follow
    assert TOKEN not in caplog.text and TOKEN not in repr(one)
    with pytest.raises(ValueError) as wrong:
        Hostinger("")
    assert "HOSTINGER_TOKEN" in str(wrong.value)


async def test_no_person_and_no_script_in_any_text(caplog: pytest.LogCaptureFixture) -> None:
    """The billing address is the operator's own, and the script holds a server's secret."""
    caplog.set_level(logging.DEBUG)
    one, _ = service({"order": ORDER, "virtual_machine": MACHINE})
    shown = repr(await one.buy(WANTED))
    said = {"message": f"wrong {TOKEN} zebediah@example.com RUNNER_SECRET", "errors": {}}
    for what, ask in {**MONEY, **REST}.items():
        for status in (422, 500):
            one, _ = service(httpx.Response(status, json=said))
            with pytest.raises((ProviderAway, ProviderRefused, Unclear)) as problem:
                await ask(one)
            shown += f"{what} {problem.value}"
    for word in ("Zebediah", "zebediah@example.com", TOKEN, "RUNNER_SECRET", "#!/bin/bash"):
        assert word not in shown and word not in caplog.text


@pytest.mark.parametrize("wrong", ["", "../orders", "a/b", "a?b", "a b", "x" * 101])
async def test_a_strange_number_never_leaves(wrong: str) -> None:
    one, fake = service()
    for ask in (one.renew, one.stop_renewing):
        with pytest.raises(ProviderRefused):
            await ask(wrong)
    assert not fake.asked
