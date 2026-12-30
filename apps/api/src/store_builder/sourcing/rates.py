"""Fresh exchange rates, once a day (011, FR-1013).

They come from ExchangeRate-API, without a key and without a cost. Its condition is a link on each
page that uses them. An answer that looks wrong is never taken: the old rates stay, with their day.
"""

import asyncio
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx

from store_builder.core.database import RateData, Record
from store_builder.marketplace.catalog import FIRST_RATES, RATES, Rates

logger = logging.getLogger(__name__)
ADDRESS = "https://open.er-api.com/v6/latest/USD"
EVERY = timedelta(hours=24)
PAUSE = 3_600.0  # seconds between two looks at whether it is time
MOST_BYTES = 100_000
KEPT = timedelta(days=400)
# How far one currency may move, in either direction. After some days without fresh rates, more is
# possible. Otherwise, a currency that really lost its value would never be renewed again.
MOST_MOVE, MOST_MOVE_LATER, LATER = Decimal("1.25"), Decimal(3), timedelta(days=7)
AHEAD = timedelta(hours=1)  # their clock may be a little ahead of ours


class WrongRates(Exception):
    """An answer that is not used."""


@dataclass(frozen=True)
class Fresh:
    made_at: datetime
    units: Mapping[str, Decimal]


def read_rates(answer: bytes, now: datetime) -> Fresh:
    """Only the currencies that we use. One that is missing or wrong spoils all of them."""
    try:
        said: Any = json.loads(answer, parse_float=Decimal, parse_constant=lambda _: None)
    except ValueError:
        raise WrongRates("not readable") from None
    if not isinstance(said, dict) or said.get("result") != "success":
        raise WrongRates("no success")
    units: Any
    made, units = said.get("time_last_update_unix"), said.get("rates")
    if said.get("base_code") != "USD" or not isinstance(units, dict):
        raise WrongRates("not for one dollar")
    if type(made) is not int or not 0 < made <= (now + AHEAD).timestamp():
        raise WrongRates("no day")
    if ends := said.get("time_eol_unix"):
        logger.warning("the service for exchange rates will end", extra={"ends": str(ends)})
    found = {}
    for name in RATES:
        value: Any = units.get(name)
        number = isinstance(value, int | Decimal) and not isinstance(value, bool)
        if not number or not 0 < value < 10_000_000:
            raise WrongRates(f"{name} is missing or wrong")
        found[name] = Decimal(value)
    if found["USD"] != 1:
        raise WrongRates("one dollar is not one dollar")
    return Fresh(datetime.fromtimestamp(made, UTC), found)


def check_move(fresh: Fresh, before: Rates, made_at: datetime) -> None:
    """Refuses a rate that jumped. More likely, something is wrong with it."""
    most = MOST_MOVE if fresh.made_at - made_at < LATER else MOST_MOVE_LATER
    for name, value in fresh.units.items():
        old = before.units.get(name, value)
        if max(value, old) > most * min(value, old):
            raise WrongRates(f"{name} jumped from {old} to {value}")


def _day(rates: Rates) -> datetime:
    return datetime.fromisoformat(rates.day).replace(tzinfo=UTC)


def _kept(record: Record | None) -> Rates:
    if record is None:
        return FIRST_RATES
    units = {name: Decimal(value) for name, value in record["rates"].items()}
    # A currency that is new in our program has its first rate until tomorrow.
    return Rates(record["_id"], {**RATES, **units})


async def rates_now(data: RateData) -> Rates:
    """The newest ones that there are, however old."""
    return _kept(await data.newest())


async def rates_before(data: RateData, moment: datetime) -> Rates:
    """Those that counted at an earlier moment."""
    return _kept(await data.before(f"{moment:%Y-%m-%d}"))


async def renew(data: RateData, client: httpx.AsyncClient, now: datetime) -> bool:
    """Whether there are new ones. Raises WrongRates or httpx.HTTPError if they stay as they are."""
    record = await data.newest()
    if record and now - record["made_at"] < EVERY:
        return False
    answer = await client.get(ADDRESS)
    if answer.status_code != 200 or len(answer.content) > MOST_BYTES:
        raise WrongRates(f"status {answer.status_code}")
    fresh, before = read_rates(answer.content, now), _kept(record)
    made_at = record["made_at"] if record else _day(before)
    if fresh.made_at <= made_at:
        return False  # they have not made newer ones yet
    check_move(fresh, before, made_at)
    await data.save(
        {
            "_id": f"{fresh.made_at:%Y-%m-%d}",
            "made_at": fresh.made_at,
            "read_at": now,
            "rates": {name: str(value) for name, value in fresh.units.items()},
            "delete_at": now + KEPT,
        }
    )
    return True


async def keep_rates(data: RateData, transport: httpx.AsyncBaseTransport | None = None) -> None:
    """Runs in the worker until it is cancelled. Without the internet, the old rates stay."""
    async with httpx.AsyncClient(timeout=20, transport=transport) as client:
        while True:
            try:
                if await renew(data, client, datetime.now(UTC)):
                    logger.info("exchange rates are fresh")
            except (WrongRates, httpx.HTTPError) as problem:
                logger.warning(
                    "exchange rates stay as they are",
                    extra={"reason": str(problem) or type(problem).__name__},
                )
            except Exception:
                logger.exception("could not renew the exchange rates")
            await asyncio.sleep(PAUSE)
