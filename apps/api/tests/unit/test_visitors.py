"""Counting visitors without following anybody (006, FR-518, FR-519)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from store_builder.deployments import visitors
from store_builder.deployments.visitors import Visitors, is_page, person_of, product_in

PHONE = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"
COMPUTER = "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
BEE, WAX = uuid4(), uuid4()


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 5, 22, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def person(address: str = "41.223.1.1", agent: str = PHONE) -> str:
    found = person_of(address, {"user-agent": agent})
    assert found
    return found


def test_ten_counted_visits(clock: Clock) -> None:
    count = Visitors(clock)
    amina, yusuf = person(), person("41.223.1.2")
    for path in ("", "candle", "candle", "jar", ""):  # Amina looks around
        count.note(BEE, amina, "looked" if path else "visitors", path)
    count.note(BEE, amina, "carts")
    count.note(BEE, amina, "orders")
    count.note(BEE, yusuf, "looked", "candle")
    count.note(BEE, person(agent=COMPUTER), "visitors")  # Amina's computer is somebody else
    count.note(WAX, amina, "visitors")
    found = count.take()
    bee = found[BEE, "2027-01-05"]
    assert bee.stages == {"visitors": 3, "looked": 2, "carts": 1, "orders": 1}
    assert bee.products == {"candle": 2, "jar": 1}
    assert found[WAX, "2027-01-05"].stages == {"visitors": 1}
    # Saved once, and the same people do not count again.
    count.note(BEE, amina, "looked", "candle")
    assert count.take() == {}


def test_the_next_day_nobody_is_known(clock: Clock) -> None:
    count = Visitors(clock)
    count.note(BEE, person(), "visitors")
    known = set(count._known)
    clock.now += timedelta(hours=3)
    count.note(BEE, person(), "visitors")
    assert not known & count._known  # the same person has another fingerprint
    days = {day: sums.stages["visitors"] for (_, day), sums in count.take().items()}
    assert days == {"2027-01-05": 1, "2027-01-06": 1}


def test_fingerprints_differ_between_stores_and_restarts(clock: Clock) -> None:
    one, two = Visitors(clock), Visitors(clock)
    one.note(BEE, person(), "visitors")
    two.note(BEE, person(), "visitors")
    assert not one._known & two._known
    before = set(one._known)
    one.note(WAX, person(), "visitors")
    assert len(one._known) == 2 * len(before)
    assert "41.223" not in repr(vars(one)) and "Android" not in repr(vars(one))


def test_an_order_after_a_restart_is_also_a_visit(clock: Clock) -> None:
    count = Visitors(clock)
    count.note(BEE, person(), "orders")
    assert count.take()[BEE, "2027-01-05"].stages == {"visitors": 1, "orders": 1}


def test_what_could_not_be_saved_is_not_lost(clock: Clock) -> None:
    count = Visitors(clock)
    count.note(BEE, person(), "looked", "candle")
    taken = count.take()
    count.note(BEE, person("41.223.1.9"), "looked", "candle")
    count.give_back(taken)
    [sums] = count.take().values()
    assert sums.stages == {"visitors": 2, "looked": 2} and sums.products == {"candle": 2}


def test_a_busy_day_needs_no_more_room(clock: Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(visitors, "MOST_KNOWN", 10)
    count = Visitors(clock)
    for number in range(50):
        count.note(BEE, person(f"41.223.2.{number}"), "visitors")
    assert len(count._known) == 10
    assert count.take()[BEE, "2027-01-05"].stages["visitors"] == 50


@pytest.mark.parametrize(
    "agent",
    [
        "", "Googlebot/2.1 (+http://www.google.com/bot.html)", "curl/8.5.0", "WhatsApp/2.23.20.0",
        "facebookexternalhit/1.1", "TelegramBot (like TwitterBot)", "python-httpx/0.27",
        "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
        "Mozilla/5.0 AppleWebKit/537.36 HeadlessChrome/126.0", "UptimeRobot/2.0",
    ],
)  # fmt: skip
def test_programs_do_not_count(agent: str) -> None:
    assert person_of("41.223.1.1", {"user-agent": agent}) is None


def test_people_do_count() -> None:
    for agent in (PHONE, COMPUTER, "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5) Safari/604.1"):
        assert person_of("41.223.1.1", {"user-agent": agent})
    assert person_of(None, {"user-agent": PHONE}) is None  # our own server cannot name them


def test_what_is_a_page() -> None:
    assert is_page({}) and is_page({"sec-fetch-dest": "document"})
    assert is_page({"sec-fetch-dest": "empty", "rsc": "1"})  # the next page of an open store
    for advance in (
        {"rsc": "1", "sec-fetch-dest": "empty", "next-router-prefetch": "1"},
        {"rsc": "1", "sec-fetch-dest": "empty", "next-router-segment-prefetch": "/_tree"},
        {"sec-purpose": "prefetch;prerender"},
        {"purpose": "prefetch"},
        {"sec-fetch-dest": "image"},
        {"sec-fetch-dest": "script"},
    ):
        assert not is_page(advance), advance


def test_which_product() -> None:
    assert product_in("/products/morning-candle") == "morning-candle"
    for other in ("/products", "/products/", "/products/a/b", "/collections/a", "/"):
        assert product_in(other) == ""
