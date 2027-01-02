"""How much work one store may cause at once, and who waits (015, FR-1408, FR-1413, FR-1414)."""

import asyncio
from collections.abc import Awaitable, Callable

import pytest

from store_builder.core.limits import of_a_store
from store_builder.deployments.line import (
    AT_ONCE,
    INSIDE,
    LASTS,
    NEW,
    SURE,
    WAIT,
    Full,
    Mark,
    Turns,
)


def run(work: Callable[[], Awaitable[None]]) -> None:
    async def all_of_it() -> None:
        await work()

    asyncio.run(all_of_it())


class Crowd:
    """People who hold their turn until they are told to go."""

    def __init__(self, turns: Turns, store: str = "bee") -> None:
        self.turns, self.store = turns, store
        self.go = asyncio.Event()
        self.order: list[str] = []
        self.tasks: list[asyncio.Task[None]] = []

    async def come(self, name: str, rank: int = NEW, copies: int = 1, count: int = 1) -> None:
        async def one() -> None:
            async with self.turns.take(self.store, rank, copies):
                self.order.append(name)
                await self.go.wait()

        self.tasks += [asyncio.create_task(one()) for _ in range(count)]
        for _ in range(3):
            await asyncio.sleep(0)

    async def leave(self) -> list[BaseException | None]:
        self.go.set()
        return await asyncio.gather(*self.tasks, return_exceptions=True)


def test_so_many_at_once_for_each_copy() -> None:
    async def work() -> None:
        for copies in (1, 3):
            crowd = Crowd(Turns())
            await crowd.come("first", copies=copies, count=AT_ONCE * copies + 5)
            assert len(crowd.order) == AT_ONCE * copies
            assert await crowd.leave() == [None] * (AT_ONCE * copies + 5)

    run(work)


def test_a_full_store_does_not_hold_up_another_one() -> None:
    async def work() -> None:
        turns = Turns()
        busy, quiet = Crowd(turns), Crowd(turns, "wax")
        await busy.come("rush", count=AT_ONCE + WAIT[NEW])
        await quiet.come("neighbor")
        assert quiet.order == ["neighbor"]
        await busy.leave()
        await quiet.leave()

    run(work)


def test_who_may_still_wait_when_it_is_full() -> None:
    async def work() -> None:
        crowd = Crowd(Turns())
        await crowd.come("first", count=AT_ONCE + WAIT[NEW])
        for rank in (NEW, INSIDE, SURE):
            if rank > NEW:
                # Those before filled what was left for them, and this one may wait all the same.
                await crowd.come("waits", rank)
                more = WAIT[rank] - crowd.turns.waiting("bee")
                await crowd.come("waits", rank, count=more)
            with pytest.raises(Full) as full:
                async with crowd.turns.take("bee", rank):
                    pass
            assert full.value.rank == rank
        await crowd.leave()
        assert crowd.turns.waiting("bee") == 0

    run(work)


def test_whoever_orders_goes_first() -> None:
    async def work() -> None:
        crowd = Crowd(Turns())
        await crowd.come("first", count=AT_ONCE)
        await crowd.come("new", NEW, count=3)
        await crowd.come("cart", INSIDE)
        await crowd.come("sure", SURE)
        await crowd.leave()
        assert crowd.order[AT_ONCE:] == ["cart", "sure", "new", "new", "new"]

    run(work)


def test_nobody_waits_forever_and_nobody_blocks_a_turn() -> None:
    async def work() -> None:
        turns = Turns(patience=0.01)
        crowd = Crowd(turns)
        await crowd.come("first", count=AT_ONCE)
        with pytest.raises(Full):
            async with turns.take("bee", SURE):
                pass
        assert turns.waiting("bee") == 0
        # Somebody who closes the page while waiting, and one who does it while it is made.
        late = asyncio.create_task(crowd.come("late"))
        await late
        crowd.tasks[-1].cancel()
        crowd.tasks[0].cancel()
        await asyncio.sleep(0.02)
        await crowd.come("next")
        assert crowd.order[-1] == "next"
        await crowd.leave()
        assert turns.empty()

    run(work)


def test_a_problem_gives_the_turn_back() -> None:
    async def work() -> None:
        turns = Turns()
        for _ in range(AT_ONCE * 3):
            with pytest.raises(ValueError, match="broken"):
                async with turns.take("bee", NEW):
                    raise ValueError("broken")
        assert turns.empty()

    run(work)


def test_a_rush_is_over_after_a_minute() -> None:
    async def work() -> None:
        now = [0.0]
        turns = Turns(lambda: now[0], patience=0.01)
        crowd = Crowd(turns)
        assert not turns.rush("bee")
        await crowd.come("first", count=AT_ONCE)
        with pytest.raises(Full):
            async with turns.take("bee", NEW):
                pass
        assert turns.rush("bee") and not turns.rush("wax")
        now[0] = 61
        assert not turns.rush("bee")
        await crowd.leave()

    run(work)


def test_the_mark_of_somebody_who_was_let_in() -> None:
    mark = Mark(b"secret")
    given = mark.make("bee", 1_000)
    assert mark.ok("bee", given, 1_000) and mark.ok("bee", given, 1_000 + LASTS - 1)
    assert not mark.ok("bee", given, 1_000 + LASTS)
    assert not mark.ok("wax", given, 1_000)  # of another store
    assert not Mark(b"other").ok("bee", given, 1_000)
    until, _, seal = given.partition(".")
    for false in (
        "",
        ".",
        "x",
        given[:-1],
        f"{int(until) + 900}.{seal}",
        f"{until}.",
        "ü.ü",
        "9" * 999,
    ):
        assert not mark.ok("bee", false, 1_000), false
    assert set(given) <= set("0123456789abcdef.")  # a time and a seal, and nothing about a person


def test_a_famous_store_may_take_more_orders() -> None:
    assert of_a_store(30, "off") == 30
    assert of_a_store(30, "on") == 600
