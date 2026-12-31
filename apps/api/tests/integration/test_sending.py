"""The right ones first, never twice, and none lost quietly (013, FR-1203 to FR-1205, FR-1242)."""

import logging
import random
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr

from store_builder.core.config import Settings
from store_builder.core.database import AccessData, Database, Record
from store_builder.core.logging import JsonFormatter
from store_builder.mail.lettr import LettrMail
from store_builder.mail.sending import give_up_old, send_next
from store_builder.mail.smtp import SmtpMail
from tests.fakes.lettr import KEY, FakeLettr, says


def settings(**more: Any) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        mongodb_uri=SecretStr("mongodb://x"),
        **{"mail_provider": "lettr", "mail_per_day": 0, "mail_per_month": 0, **more},
    )


class Post:
    """The queue, and a worker that a test moves on by hand."""

    def __init__(self, db: Database) -> None:
        self.db, self.access, self.lettr = db, AccessData(db), FakeLettr()
        self.mail: Any = LettrMail(KEY, "Store Builder <hello@store.example>", self.lettr)
        self.settings = settings()

    async def person(self, email: str) -> Record:
        user = {
            "_id": uuid4(),
            "email": email,
            "password_hash": "x" * 60,
            "created_at": datetime.now(UTC),
        }
        await self.db["users"].insert_one(user)
        return user

    async def tell(self, kind: str, email: str) -> None:
        user = await self.person(email)
        await self.access.tell(kind, email, user["_id"])

    async def go(self) -> bool:
        return await send_next(self.access, self.mail, self.settings)

    async def all(self) -> int:
        done = 0
        while await self.go():
            done += 1
        return done

    async def later(self, **time: float) -> None:
        """As if so much time had passed."""
        back = timedelta(**time).total_seconds() * 1000
        moved = {name: {"$subtract": [f"${name}", back]} for name in ("created_at", "next_at")}
        await self.db["messages"].update_many({"state": "waiting"}, [{"$set": moved}])
        unclear = {"unclear_since": {"$subtract": ["$unclear_since", back]}}
        there = {"state": "waiting", "unclear_since": {"$exists": True}}
        await self.db["messages"].update_many(there, [{"$set": unclear}])
        for name in ("wait_until", "day_until", "hour_until", "month_until"):
            await self.db["server"].update_many(
                {"_id": "mail", name: {"$exists": True}},
                [{"$set": {name: {"$subtract": [f"${name}", back]}}}],
            )

    async def states(self) -> list[str]:
        found = await self.db["messages"].find().sort("created_at", 1).to_list()
        return [one["state"] for one in found]

    async def counted(self) -> dict[str, int]:
        total: dict[str, int] = {}
        for one in await self.db["mail_days"].find().to_list():
            for name in ("sent", "failed", "unknown"):
                total[name] = total.get(name, 0) + one.get(name, 0)
        return {name: number for name, number in total.items() if number}


@pytest.fixture
def post(app_db: Database) -> Post:
    return Post(app_db)


async def test_the_most_urgent_first(post: Post) -> None:
    for number, kind in enumerate(("supplier_changed", "plan_ends", "room", "password_changed")):
        await post.tell(kind, f"{number}@example.com")
    assert await post.all() == 4
    assert [one["tag"] for one in post.lettr.asked] == [
        "password_changed", "plan_ends", "room", "supplier_changed",
    ]  # fmt: skip


async def test_500_others_do_not_matter(post: Post) -> None:
    """SC-1204: the next one to go is the one for a password."""
    now = datetime.now(UTC)
    user = await post.person("busy@example.com")
    waiting = {"kind": "plan_ends", "rank": 2, "email": user["email"], "user_id": user["_id"]}
    waiting |= {"state": "waiting", "tries": 0, "created_at": now, "next_at": now}
    await post.db["messages"].insert_many([{"_id": uuid4(), **waiting} for _ in range(500)])
    await post.tell("password", "amina@example.com")
    assert await post.go()
    assert [one["tag"] for one in post.lettr.asked] == ["password"]


async def test_the_reserve_of_a_day(post: Post) -> None:
    post.settings = settings(mail_per_day=10, mail_per_month=3000)
    for number in range(12):
        await post.tell("plan_ends", f"{number}@example.com")
    assert await post.all() == 8  # the last two are for the first rank
    for number in range(3):
        await post.tell("password_changed", f"p{number}@example.com")
    assert await post.all() == 2
    assert (await post.states()).count("waiting") == 5
    tries = await post.db["messages"].distinct("tries", {"state": "waiting"})
    assert tries == [0]  # waiting is no failed try


async def test_what_lettr_says_counts_too(post: Post) -> None:
    """A new account has a lower limit, which is written nowhere."""
    post.settings = settings(mail_per_day=100, mail_per_month=3000)
    until = str(int((datetime.now(UTC) + timedelta(hours=1)).timestamp()))
    post.lettr.headers = {"X-Hourly-Limit": "10", "X-Hourly-Remaining": "2"}
    post.lettr.headers["X-Hourly-Reset"] = until
    for number in range(3):
        await post.tell("plan_ends", f"{number}@example.com")
    assert await post.all() == 1
    post.lettr.headers = {}
    await post.later(hours=1.1)
    assert await post.all() == 2


async def test_a_day_that_is_used_up_loses_nothing(post: Post) -> None:
    until = str(int((datetime.now(UTC) + timedelta(hours=5)).timestamp()))
    post.lettr.next = [says(429, "daily_quota_exceeded", X_Daily_Reset=until)]
    await post.tell("password_changed", "a@example.com")
    await post.tell("plan_ends", "b@example.com")
    assert await post.all() == 0 and await post.all() == 0
    assert len(post.lettr.asked) == 1  # it does not ask in vain
    await post.later(hours=5.1)
    assert await post.all() == 2 and await post.counted() == {"sent": 2}


async def test_a_wrong_setting_loses_nothing(post: Post, app_db: Database) -> None:
    post.lettr.next = [says(401), says(400, "unconfigured_domain")]
    await post.tell("password_changed", "a@example.com")
    assert await post.all() == 0
    first = (await post.access.mail.state())["wrong_since"]
    await post.later(minutes=11)
    assert await post.all() == 0
    assert (await post.access.mail.state())["wrong_since"] == first
    await post.later(minutes=11)
    assert await post.all() == 1
    assert "wrong_since" not in await post.access.mail.state()


async def test_given_up_after_three_days_and_not_before(post: Post) -> None:
    post.lettr.next = ["away"] * 200
    await post.tell("password_changed", "a@example.com")
    for _ in range(70):
        await post.all()
        await post.later(hours=1)
    assert await post.states() == ["waiting"]
    for _ in range(4):
        await post.all()
        await post.later(hours=1)
    assert await post.states() == ["failed"] and await post.counted() == {"failed": 1}
    assert 60 < len(post.lettr.asked) < 80


async def test_given_up_also_while_nothing_can_be_sent(post: Post) -> None:
    await post.tell("password_changed", "a@example.com")
    await post.later(days=2.9)
    assert await give_up_old(post.access, datetime.now(UTC)) == 0
    await post.later(days=0.2)
    assert await give_up_old(post.access, datetime.now(UTC)) == 1
    assert await post.states() == ["failed"]


async def test_not_known_is_not_repeated_after_a_day(post: Post) -> None:
    """Lettr forgets the number after 24 hours, and would deliver it again."""
    post.lettr.next = ["lost"]
    await post.tell("password_changed", "a@example.com")
    await post.all()
    await post.later(hours=23.1)
    await post.all()
    assert len(post.lettr.asked) == 1
    assert await post.states() == ["unknown"] and await post.counted() == {"unknown": 1}


async def test_a_clear_no_after_an_unclear_try_stays_unclear(post: Post) -> None:
    post.lettr.next = ["lost", "away", "away"]
    await post.tell("password_changed", "a@example.com")
    for _ in range(3):
        await post.all()
        await post.later(hours=8)
    await post.all()
    assert await post.states() == ["unknown"] and len(post.lettr.asked) == 3


async def test_the_link_that_arrived_still_works(post: Post) -> None:
    """The second try writes another link, and Lettr answers that the first one arrived."""
    post.lettr.next = ["lost"]
    await post.tell("password", "amina@example.com")
    await post.all()
    await post.later(minutes=2)
    await post.all()
    assert post.lettr.got["amina@example.com"] == 1 and await post.states() == ["sent"]
    assert await post.db["links"].count_documents({"used_at": {"$exists": False}}) == 2
    await post.access.tell("password", "amina@example.com")  # a new wish ends both
    await post.all()
    assert await post.db["links"].count_documents({}) == 1


async def test_a_stop_in_the_middle(post: Post, monkeypatch: pytest.MonkeyPatch) -> None:
    """The program ends after Lettr took the letter, and before it was written down."""
    await post.tell("password_changed", "a@example.com")

    async def stopped(*_: Any) -> None:
        raise RuntimeError("the program was stopped")

    with monkeypatch.context() as patched:
        patched.setattr(AccessData, "message_done", stopped)
        with pytest.raises(RuntimeError):
            await post.go()
    assert not await post.go()  # nobody else takes it at once
    await post.later(minutes=6)
    assert await post.go()
    assert post.lettr.got["a@example.com"] == 1 and await post.states() == ["sent"]


async def test_a_service_without_such_a_number_is_never_asked_twice(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Breaks:
        def __init__(self, *_: Any, **__: Any) -> None: ...
        def __enter__(self) -> "Breaks":
            return self

        def __exit__(self, *_: object) -> None: ...
        def login(self, *_: str) -> None: ...
        def send_message(self, _: Any) -> None:
            raise ConnectionResetError

    monkeypatch.setattr("smtplib.SMTP_SSL", Breaks)
    post.mail = SmtpMail("mail.example", 465, "u", "p", "a@store.example")
    post.settings = settings(mail_provider="smtp")
    await post.tell("password_changed", "a@example.com")
    await post.all()
    assert await post.states() == ["unknown"]


async def test_a_bad_address_stops_nobody_else(
    post: Post, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    post.lettr.next = [says(422, "validation_error", {"to.0": ["amina@example.com"]})]
    await post.tell("password_changed", "amina@example.com")
    await post.tell("password_changed", "b@example.com")
    assert await post.all() == 2
    assert await post.counted() == {"failed": 1, "sent": 1}
    written = "".join(JsonFormatter().format(record) for record in caplog.records)
    assert "amina" not in written and KEY not in written and "hello@" not in written


async def test_whom_it_was_for_is_not_kept(post: Post) -> None:
    await post.tell("password_changed", "a@example.com")
    await post.all()
    [message] = await post.db["messages"].find().to_list()
    assert "email" not in message
    assert timedelta(days=29) < message["over_at"] - datetime.now(UTC) < timedelta(days=31)
    [day] = await post.db["mail_days"].find().to_list()
    assert day["kind"] == "password_changed" and "a@example.com" not in repr(day)


async def test_a_thousand_with_broken_connections(post: Post) -> None:
    """SC-1203: none twice, and none lost."""
    chance = random.Random(13)  # noqa: S311
    now = datetime.now(UTC)
    people = [
        {"_id": uuid4(), "email": f"{n}@example.com", "password_hash": "x" * 60, "created_at": now}
        for n in range(1000)
    ]
    await post.db["users"].insert_many(people)
    base = {"kind": "password_changed", "rank": 1, "state": "waiting", "tries": 0}
    base |= {"created_at": now, "next_at": now}
    await post.db["messages"].insert_many(
        [{"_id": uuid4(), **base, "email": one["email"], "user_id": one["_id"]} for one in people]
    )
    ways: list[Any] = ["good", "good", "lost", "away", says(500), says(503), says(429)]
    for _ in range(12):
        post.lettr.next = [chance.choice(ways) for _ in range(1000)]
        await post.all()
        await post.later(hours=1.01)
    post.lettr.next = []
    await post.all()
    assert len(post.lettr.got) == 1000 and set(post.lettr.got.values()) == {1}
    assert set(await post.states()) == {"sent"} and await post.counted() == {"sent": 1000}
