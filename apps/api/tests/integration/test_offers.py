"""The worker saves the provider's offers every hour, and pages read only that (010, FR-908,
FR-910, NFR-901, R13)."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.core.database import Database, HostingData
from store_builder.health.outside import Outside
from store_builder.health.status import PARTS
from store_builder.hosting import offers as offers_program
from store_builder.hosting.base import Offer, ProviderAway, ProviderRefused
from store_builder.hosting.hostinger import Hostinger
from store_builder.hosting.offers import EVERY, SOON, keep_offers, save_offers
from store_builder.hosting.pretend import MONTH, Pretend
from store_builder.hosting.providers import open_provider

NOW = datetime(2027, 1, 1, tzinfo=UTC)
SECRET = "an-invented-secret-that-is-long-enough"


async def test_what_is_saved_can_be_read_without_the_provider(app_db: Database) -> None:
    data, provider = HostingData(app_db), Pretend()
    await save_offers(provider, data, NOW)
    found = await data.offers(NOW)
    assert found and found["at"] == NOW
    assert found["offers"] == await provider.offers()  # the same, and not only similar
    assert isinstance(found["offers"][0], Offer) and found["offers"][0].item_id == MONTH
    assert found["data_centers"][0].keys() == {"id", "name"}
    assert found["templates"][0].keys() == {"id", "name"}


async def test_a_size_that_nobody_knows_stays_unknown(app_db: Database) -> None:
    class Silent(Pretend):
        async def offers(self) -> list[Offer]:
            return [Offer("x", "KVM 2", 1_799, 899, 1, None, None, None)]

    await save_offers(Silent(), HostingData(app_db), NOW)
    found = await HostingData(app_db).offers(NOW)
    assert found and found["offers"][0].memory_mb is None


async def test_old_prices_are_not_used(app_db: Database) -> None:
    data = HostingData(app_db)
    assert await data.offers(NOW) is None  # nothing was ever saved
    await save_offers(Pretend(), data, NOW)
    assert await data.offers(NOW + timedelta(hours=24)) is not None
    assert await data.offers(NOW + timedelta(hours=24, seconds=1)) is None
    # A clock that went wrong makes nothing last for ever.
    assert await data.offers(NOW - timedelta(hours=1)) is None


async def test_new_prices_replace_all_old_ones(app_db: Database) -> None:
    data, provider = HostingData(app_db), Pretend()
    await save_offers(provider, data, NOW)
    provider.price = 2_500
    later = NOW + timedelta(hours=1)
    await save_offers(provider, data, later)
    found = await data.offers(later)
    assert found and {one.price for one in found["offers"]} == {2_500} and found["at"] == later
    assert await app_db["hosting_offers"].count_documents({}) == 1


@pytest.mark.parametrize("what", ["offers", "data_centers", "templates"])
async def test_all_or_nothing(app_db: Database, what: str) -> None:
    """If one of the three does not come, what was there stays, with its age."""
    data, provider = HostingData(app_db), Pretend()
    await save_offers(provider, data, NOW)
    provider.price = 2_500
    provider.mistakes[what] = ["never_arrived"]
    with pytest.raises(ProviderAway):
        await save_offers(provider, data, NOW + timedelta(hours=1))
    found = await data.offers(NOW + timedelta(hours=1))
    assert found and found["at"] == NOW and found["offers"][0].price == 1_799


# The loop of the worker


async def run(
    monkeypatch: pytest.MonkeyPatch, save: Callable[..., Awaitable[None]], rounds: int
) -> tuple[list[float], Outside]:
    """How long it waits after each round, and what it told the watcher."""
    waited: list[float] = []

    async def sleep(seconds: float) -> None:
        waited.append(seconds)
        if len(waited) == rounds:
            raise asyncio.CancelledError

    monkeypatch.setattr(offers_program, "save_offers", save)
    monkeypatch.setattr(offers_program.asyncio, "sleep", sleep)
    clock = iter(NOW + timedelta(minutes=10 * n) for n in range(1_000))
    outside = Outside(lambda: next(clock))
    with pytest.raises(asyncio.CancelledError):
        await keep_offers(Pretend(), None, outside)  # type: ignore[arg-type]
    return waited, outside


async def test_every_hour_and_sooner_after_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    problems: list[Exception | None] = [
        None, ProviderAway("slow"), ProviderAway("busy", 42), ProviderAway("busy", 9_999),
        ProviderRefused("status 401"), RuntimeError("the database is away"), None,
    ]  # fmt: skip

    async def save(*_: Any) -> None:
        if problem := problems.pop(0):
            raise problem

    waited, _ = await run(monkeypatch, save, 7)
    # Never sooner than they want. A wrong key does not become right by asking often.
    assert waited == [EVERY, SOON, SOON, 9_999, EVERY, SOON, EVERY]
    assert (EVERY, SOON) == (3_600, 600)


async def test_the_operator_is_told_when_it_keeps_failing(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [False] * 6

    async def save(*_: Any) -> None:
        if not answers.pop(0):
            raise ProviderAway("slow")

    _, outside = await run(monkeypatch, save, 6)
    assert outside.trouble() == ["hosting"] and "hosting" in PARTS
    answers = [False] * 6 + [True]
    _, outside = await run(monkeypatch, save, 7)
    assert outside.trouble() == []


# Which provider, and who has the key


def settings(**changes: Any) -> Settings:
    base = Settings(_env_file=None, mongodb_uri=SecretStr("mongodb://127.0.0.1/"))
    return base.model_copy(update=changes)


async def test_which_provider(caplog: pytest.LogCaptureFixture) -> None:
    assert open_provider(settings()) is None
    assert isinstance(open_provider(settings(hosting_provider="pretend")), Pretend)
    real = {"hosting_provider": "hostinger", "hostinger_token": SecretStr("invented-token")}
    real |= {"hosting_address": "203.0.113.7", "hosting_version": "1"}
    found = open_provider(settings(**real))
    assert isinstance(found, Hostinger)
    await found.close()
    # Something is missing: no servers, and everything else of the worker goes on.
    assert open_provider(settings(**{**real, "hosting_address": ""})) is None
    assert "HOSTING_ADDRESS" in caplog.text and "invented-token" not in caplog.text


def test_only_the_worker_has_the_key() -> None:
    """No page, and no other program, can even open the provider (NFR-901)."""
    source = Path(offers_program.__file__).parents[1]
    words = ("open_provider", "hostinger_token", "hosting.hostinger", "keep_offers(")
    found = {
        (path.relative_to(source).as_posix(), word)
        for path in source.rglob("*.py")
        for word in words
        if word in path.read_text(encoding="utf-8")
    }
    assert found == {
        ("core/config.py", "hostinger_token"),
        ("hosting/providers.py", "open_provider"), ("hosting/providers.py", "hostinger_token"),
        ("hosting/providers.py", "hosting.hostinger"),
        ("hosting/offers.py", "keep_offers("),
        ("jobs/worker.py", "open_provider"), ("jobs/worker.py", "keep_offers("),
    }  # fmt: skip
