"""Credits switched on, for one owner with a running plan. For several groups of tests."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from store_builder.core.database import CreditData, Database, StoreData
from store_builder.jobs.queue import ClaimedJob, JobQueueData, cancel, claim_next, enqueue
from store_builder.usage.limits import NORMAL, Allowance, Needs

MONTH = timedelta(days=30)


async def switch_on(database: Database, since: datetime | None = None) -> None:
    """The operator cannot choose the day yet (T777), so it is written into the database."""
    now = datetime.now(UTC)
    day = {"credits_from": since or now - timedelta(days=1), "updated_at": now}
    await database["settings"].update_one({"_id": "owners"}, {"$set": day}, upsert=True)


async def give_plan(database: Database, account_id: UUID, credits: int = 300,
                    days: float = 30) -> None:  # fmt: skip
    """A plan that runs, and one purse with its credits."""
    now = datetime.now(UTC)
    until = now + timedelta(days=days)
    plan = {
        "name": "Small", "limits": NORMAL, "since": now - MONTH, "paid_until": until,
        "warned": [], "stopped": False, "credits": 300,
    }  # fmt: skip
    await database["users"].update_one({"_id": account_id}, {"$set": {"plan": plan}})
    if credits:
        key = f"month:{uuid4()}"
        await CreditData(database).change(
            account_id, now, key, lambda book: book.add("month", credits, now + MONTH, key)
        )


async def left(database: Database, account_id: UUID) -> int:
    return (await CreditData(database).read(account_id, datetime.now(UTC))).left


async def begin(database: Database, account_id: UUID, kind: str = "edit_store",
                agreed: int | None = 12, by: UUID | None = None, store_id: UUID | None = None,
                needs: Needs | None = None, runs: bool | None = None,
                ) -> tuple[StoreData, dict[str, Any]]:  # fmt: skip
    """Work in a store, with the price that was on the button.

    `runs` is what was true when the request began. Without it, the database is asked.
    """
    store = StoreData(database, store_id or uuid4())
    prices = await CreditData(database).prices(datetime.now(UTC))
    if runs is None:
        runs = await CreditData(database).runs(account_id, datetime.now(UTC))
    store.allowance = Allowance(account_id, NORMAL, prices, agreed, runs)
    return store, await enqueue(store, kind, 1, by or account_id, needs=needs)


async def end(database: Database, store: StoreData, job: dict[str, Any], how: str,
              used: dict[str, int], code: str = "unexpected") -> None:  # fmt: skip
    """`used` is what the work has used until then."""
    change = {"$set": {"usage": used}}
    if how == "cancelled":
        await database["jobs"].update_one({"_id": job["_id"]}, change)
        await cancel(store, job["_id"], job["requested_by"])
        return
    mine = await claim_next(JobQueueData(database), timedelta(seconds=30))
    assert isinstance(mine, ClaimedJob) and mine.id == job["_id"]
    await database["jobs"].update_one({"_id": job["_id"]}, change)
    await (mine.succeed() if how == "succeeded" else mine.fail(code))
