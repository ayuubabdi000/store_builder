"""Finished answers in memory: for how long, for whom, and how many (015, FR-1402, R1)."""

import asyncio
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

import pytest

from store_builder.deployments.kept import Answer, Kept, Remembered

ONE, TWO = uuid4(), uuid4()


class Maker:
    """Counts how often something really had to be made."""

    def __init__(self, body: bytes = b"page", status: int = 200) -> None:
        self.body, self.status, self.times = body, status, 0

    async def __call__(self) -> Answer:
        self.times += 1
        await asyncio.sleep(0)
        return Answer(self.status, {"content-type": "text/html"}, self.body)


def kept(now: list[float], **more: int) -> Kept:
    return Kept(lambda: now[0], **more)


def run(work: Callable[[], Awaitable[None]]) -> None:
    async def all_of_it() -> None:
        await work()

    asyncio.run(all_of_it())


def test_a_page_is_made_once_in_ten_seconds() -> None:
    async def work() -> None:
        now, make = [0.0], Maker()
        pages = kept(now)
        for second in (0.0, 5.0, 9.9):
            now[0] = second
            assert (await pages.get(ONE, ("/",), make, 10)).body == b"page"
        assert make.times == 1
        now[0] = 10.0
        await pages.get(ONE, ("/",), make, 10)
        assert make.times == 2

    run(work)


def test_the_time_counts_from_the_beginning_of_making_it() -> None:
    """A price that changes while a page is made must not be shown for longer than promised."""

    async def work() -> None:
        now, times = [0.0], 0

        async def slow() -> Answer:
            nonlocal times
            times += 1
            now[0] += 8
            return Answer(200, {}, b"old price")

        pages = kept(now)
        await pages.get(ONE, ("/",), slow, 10)
        now[0] = 10.5
        await pages.get(ONE, ("/",), slow, 10)
        assert times == 2

    run(work)


def test_many_at_the_same_moment_wait_for_one() -> None:
    async def work() -> None:
        pages, make = kept([0.0]), Maker()
        found = await asyncio.gather(*(pages.get(ONE, ("/",), make, 10) for _ in range(1_000)))
        assert make.times == 1 and {one.body for one in found} == {b"page"}

    run(work)


def test_somebody_who_leaves_takes_nothing_from_the_others() -> None:
    async def work() -> None:
        pages, make = kept([0.0]), Maker()
        first = asyncio.create_task(pages.get(ONE, ("/",), make, 10))
        second = asyncio.create_task(pages.get(ONE, ("/",), make, 10))
        await asyncio.sleep(0)
        first.cancel()
        assert (await second).body == b"page" and make.times == 1

    run(work)


@pytest.mark.parametrize("status", [302, 404, 500, 502, 503])
def test_only_a_good_answer_is_kept(status: int) -> None:
    async def work() -> None:
        pages, make = kept([0.0]), Maker(status=status)
        for _ in range(2):
            assert (await pages.get(ONE, ("/",), make, 10)).status == status
        assert make.times == 2

    run(work)


def test_a_problem_reaches_everybody_and_is_not_kept() -> None:
    async def work() -> None:
        pages, times = kept([0.0]), 0

        async def broken() -> Answer:
            nonlocal times
            times += 1
            await asyncio.sleep(0)
            raise ValueError("no answer")

        both = [pages.get(ONE, ("/",), broken, 10) for _ in range(2)]
        found = await asyncio.gather(*both, return_exceptions=True)
        assert [type(one) for one in found] == [ValueError, ValueError] and times == 1
        assert (await pages.get(ONE, ("/",), Maker(), 10)).body == b"page"

    run(work)


def test_stores_and_everything_in_the_key_stay_apart() -> None:
    async def work() -> None:
        pages = kept([0.0])
        for store in (ONE, TWO):
            for key in (("v1", "/"), ("v2", "/"), ("v1", "/?a=1"), ("v1", "/", "rsc")):
                body = f"{store} {key}".encode()
                assert (await pages.get(store, key, Maker(body), 10)).body == body
                assert (await pages.get(store, key, Maker(b"wrong"), 10)).body == body

    run(work)


def test_the_memory_has_a_limit() -> None:
    async def work() -> None:
        now = [0.0]
        pages = kept(now, most=10_000, most_each=6_000, most_one=3_000)

        async def put(store: UUID, name: str, size: int) -> Maker:
            make = Maker(b"x" * size)
            await pages.get(store, (name,), make, 10)
            return make

        for number in range(50):
            await put(ONE, f"/{number}", 1_000)
            assert pages.size <= 6_000  # one store cannot take the place of all others
        make = Maker(b"new")
        await pages.get(ONE, ("/49",), make, 10)
        assert make.times == 0  # the newest is there
        await pages.get(ONE, ("/0",), make, 10)
        assert make.times == 1  # the oldest had to go
        for store in (uuid4(), uuid4(), uuid4()):
            for number in range(5):
                await put(store, f"/{number}", 1_000)
                assert pages.size <= 10_000
        before = pages.size
        big = await put(TWO, "/big", 3_001)
        assert pages.size == before  # shown, and not kept
        await pages.get(TWO, ("/big",), big, 10)
        assert big.times == 2

    run(work)


def test_what_is_over_leaves_the_memory() -> None:
    async def work() -> None:
        now = [0.0]
        pages = kept(now)
        await pages.get(ONE, ("/",), Maker(), 10)
        await pages.get(ONE, ("/file",), Maker(), 3_600)
        full = pages.size
        now[0] = 11
        pages.sweep()
        assert 0 < pages.size < full
        now[0] = 3_601
        pages.sweep()
        assert pages.size == 0

    run(work)


def test_what_an_address_shows_is_remembered_for_a_moment() -> None:
    async def work() -> None:
        now, asked, answer = [0.0], [], "first"

        async def find(name: str) -> str:
            asked.append(name)
            return answer

        known = Remembered(find, lambda: now[0], most=3)
        assert [await known.get("a") for _ in range(3)] == ["first"] * 3 and asked == ["a"]
        answer = "second"
        now[0] = 4.9
        assert await known.get("a") == "first"
        assert await known.get("a", fresh=True) == "second"  # and remembered from now on
        assert await known.get("a") == "second" and asked == ["a", "a"]
        now[0] = 10.0
        await known.get("a")
        assert len(asked) == 3
        for name in "bcdefg":  # made-up addresses cannot fill the memory
            await known.get(name)
            assert len(known) <= 3

    run(work)


def test_without_the_database_nothing_old_is_used() -> None:
    async def work() -> None:
        now, away = [0.0], False

        async def find(name: str) -> str:
            if away:
                raise ConnectionError
            return name

        known = Remembered(find, lambda: now[0])
        await known.get("a")
        now[0], away = 5.0, True
        with pytest.raises(ConnectionError):
            await known.get("a")

    run(work)
