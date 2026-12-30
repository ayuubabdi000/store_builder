"""Exchange rates: fresh once a day, and never a wrong one (011, FR-1013)."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest

from store_builder.marketplace.catalog import FIRST_RATES, RATES
from store_builder.sourcing.rates import ADDRESS, WrongRates, rates_now, read_rates, renew

NOW = datetime(2026, 12, 30, 9, tzinfo=UTC)
MADE = datetime(2026, 12, 30, 0, 2, 31, tzinfo=UTC)
USUAL = {name: float(value) for name, value in RATES.items()} | {"SOS": 571.2}


class Kept:
    """Stands in for the database."""

    def __init__(self) -> None:
        self.records: dict[str, Any] = {}

    async def newest(self) -> Any:
        return self.records[max(self.records)] if self.records else None

    async def save(self, record: Any) -> None:
        self.records[record["_id"]] = record


def answer(made: datetime = MADE, rates: Any = None, **changes: Any) -> bytes:
    body = {
        "result": "success",
        "base_code": "USD",
        "time_last_update_unix": int(made.timestamp()),
        "time_eol_unix": 0,
        "rates": USUAL if rates is None else rates,
        **changes,
    }
    return json.dumps(body).encode()


async def ask(data: Any, content: bytes, now: datetime = NOW, status: int = 200) -> bool:
    asked = []

    def reply(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        return httpx.Response(status, content=content)

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
        done = await renew(data, client, now)
    assert set(asked) <= {ADDRESS}
    return done if asked else False


async def test_fresh_rates_are_used_with_their_day() -> None:
    data: Any = Kept()
    assert await rates_now(data) == FIRST_RATES
    assert await ask(data, answer(rates={**USUAL, "KES": 131.4567}))
    fresh = await rates_now(data)
    assert fresh.day == "2026-12-30" and fresh.units["KES"] == Decimal("131.4567")
    assert "SOS" not in fresh.units  # only what we use is kept
    assert data.records["2026-12-30"]["delete_at"] > NOW + timedelta(days=300)


async def test_only_once_a_day() -> None:
    data: Any = Kept()
    assert await ask(data, answer())
    newer = answer(MADE + timedelta(days=1), {**USUAL, "KES": 140})
    assert not await ask(data, newer, NOW + timedelta(hours=14))
    assert (await rates_now(data)).day == "2026-12-30"
    assert await ask(data, newer, NOW + timedelta(hours=16))
    assert (await rates_now(data)).units["KES"] == 140
    # They have not made new ones yet.
    assert not await ask(data, newer, NOW + timedelta(days=3))


WRONG = [
    b"<html>busy</html>",
    b"[]",
    answer(result="error"),
    answer(base_code="EUR"),
    answer(rates={}),
    answer(rates={k: v for k, v in USUAL.items() if k != "CNY"}),
    answer(rates={**USUAL, "CNY": 0}),
    answer(rates={**USUAL, "CNY": -7}),
    answer(rates={**USUAL, "CNY": "6.7"}),
    answer(rates={**USUAL, "CNY": True}),
    answer(rates={**USUAL, "CNY": float("nan")}),
    answer(rates={**USUAL, "USD": 2}),
    answer(time_last_update_unix=None),
    answer(NOW + timedelta(days=2)),
]


@pytest.mark.parametrize("content", WRONG)
async def test_a_wrong_answer_changes_nothing(content: bytes) -> None:
    data: Any = Kept()
    await ask(data, answer(MADE - timedelta(days=2)))
    before = dict(data.records)
    assert before
    with pytest.raises(WrongRates):
        await ask(data, content)
    assert data.records == before and (await rates_now(data)).day == "2026-12-28"


async def test_no_answer() -> None:
    data: Any = Kept()
    with pytest.raises(WrongRates):
        await ask(data, answer(), status=429)
    assert await rates_now(data) == FIRST_RATES


@pytest.mark.parametrize("factor", [0.7, 1.3, 10])
async def test_a_jump_is_not_believed(factor: float) -> None:
    data: Any = Kept()
    assert await ask(data, answer())
    strange = {**USUAL, "NGN": USUAL["NGN"] * factor}
    with pytest.raises(WrongRates, match="NGN jumped"):
        await ask(data, answer(MADE + timedelta(days=1), strange), NOW + timedelta(days=1))
    assert (await rates_now(data)).day == "2026-12-30"


async def test_a_currency_that_really_fell_is_believed_after_a_week() -> None:
    data: Any = Kept()
    assert await ask(data, answer())
    fallen = {**USUAL, "NGN": USUAL["NGN"] * 1.6}
    for days, taken in ((1, False), (6, False), (7, True)):
        later = timedelta(days=days)
        if taken:
            assert await ask(data, answer(MADE + later, fallen), NOW + later)
        else:
            with pytest.raises(WrongRates):
                await ask(data, answer(MADE + later, fallen), NOW + later)
    # Something impossible is never believed.
    late = timedelta(days=40)
    with pytest.raises(WrongRates):
        await ask(data, answer(MADE + late, {**fallen, "KES": 13}), NOW + late)


def test_no_digit_is_lost() -> None:
    assert read_rates(answer(rates={**USUAL, "GBP": 0.784123}), NOW).units["GBP"] == Decimal(
        "0.784123"
    )
