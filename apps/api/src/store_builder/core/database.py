"""The only application module that may use the MongoDB driver.

Store-owned records are reachable only through StoreData, which is opened for one store.
The few reads that happen before a store is known are narrow functions on AccountData.
"""

import hashlib
import logging
import re
import secrets
from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pymongo import AsyncMongoClient, MongoClient, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import BulkWriteError, ConnectionFailure, DuplicateKeyError, OperationFailure

from store_builder.core.days import add_months
from store_builder.credits.costs import cost_of, entry_of
from store_builder.credits.months import months_of, rest_of
from store_builder.credits.prices import FIRST, NOTICE, fives
from store_builder.credits.purses import Ledger, NoPlan, split
from store_builder.hosting.approval import (
    IN_THE_WAY,
    Began,
    Refusal,
    Wanted,
    fits_nobody,
    forbidden,
    in_the_way,
    server_cost,
    with_tax,
)
from store_builder.hosting.base import Offer
from store_builder.hosting.capacity import (
    KEPT,
    MAIN,
    MOST_COPIES,
    MOVING,
    in_order,
    leaves_enough,
    reserved_in,
    takes_new,
)
from store_builder.hosting.limits import grace_days, missing
from store_builder.hosting.money import Book, share_of
from store_builder.mail.choices import AT_FIRST, wants
from store_builder.mail.kinds import KINDS as MESSAGE_KINDS

logger = logging.getLogger(__name__)
Record = dict[str, Any]
Client = AsyncMongoClient[Record]
Database = AsyncDatabase[Record]
# The end of a plan, from the present one and the months that are paid.
Until = Callable[[Record | None, int], datetime]

# Add a collection here when a migration creates one that belongs to a store.
STORE_COLLECTIONS = frozenset(
    {
        "briefs",
        "jobs",
        "events",
        "brand_profiles",
        "products",
        "product_sources",
        "product_candidates",
        "search_photos",
        "store_images",
        "store_configs",
        "store_versions",
        "change_requests",
        "deployments",
        "approvals",
        "carts",
        "orders",
        "stock",
        "selling",
        "image_sizes",
        "codes",
        "code_uses",
        "receipts",
        "visit_days",
        "store_loads",
        "server_requests",
        "helpers",
        "request_photos",
        "product_reviews",
        "sourcing",
        "product_costs",
        "source_changes",
        "photo_drafts",
        "mail_choices",
        "readers",
        "newsletters",
    }
)

# Stages that read or write another collection, and so could leave the store.
_FORBIDDEN_STAGES = frozenset(
    {"$lookup", "$graphLookup", "$unionWith", "$out", "$merge", "$documents"}
)


# Raised while the database cannot be reached. Named here so other modules need no driver import.
DatabaseUnavailable = ConnectionFailure


class DuplicateRecord(Exception):
    """A unique value is already taken."""


class ConditionFailed(Exception):
    """The record that a change depended on was no longer as expected, so nothing was saved."""


class UnsafeQuery(Exception):
    """Code tried to step outside its store."""


def connect(uri: str) -> Client:
    return AsyncMongoClient(
        uri, serverSelectionTimeoutMS=5000, tz_aware=True, uuidRepresentation="standard"
    )


async def require_replica_set(client: Client) -> None:
    """Stop at startup if transactions are impossible, not when the first order is placed."""
    hello = await client.admin.command("hello")
    if not hello.get("setName"):
        raise RuntimeError("MongoDB must run as a replica set, because orders need transactions.")


class _Checkpoints(MongoDBSaver):
    """Uses the collections and indexes from the migrations.

    The library would create them itself, which the application's database user may not do.
    """

    def __init__(self, client: MongoClient[Record], name: str) -> None:
        BaseCheckpointSaver.__init__(self)
        self.client = client
        self.db = client[name]
        self.checkpoint_collection = self.db["checkpoints"]
        self.writes_collection = self.db["checkpoint_writes"]
        self.ttl = None
        self.serde = JsonPlusSerializer()


@contextmanager
def open_checkpoints(uri: str, name: str) -> Iterator[BaseCheckpointSaver[Any]]:
    """Where a workflow keeps its place. Only the worker uses this, one job at a time."""
    client: MongoClient[Record] = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
    try:
        yield _Checkpoints(client, name)
    finally:
        client.close()


async def is_ready(client: Client) -> bool:
    hello = await client.admin.command("hello")
    return bool(hello.get("isWritablePrimary"))


def _uses(value: Any, names: frozenset[str]) -> bool:
    if isinstance(value, Mapping):
        return any(key in names or _uses(item, names) for key, item in value.items())
    if isinstance(value, list | tuple):
        return any(_uses(item, names) for item in value)
    return False


async def _together[T](database: Database, work: Callable[[AsyncClientSession], Awaitable[T]]) -> T:
    """Runs every write in `work` or none of them, trying again if another change got in the way."""
    async with database.client.start_session() as session:
        return await session.with_transaction(work)


@dataclass(frozen=True)
class Insert:
    """Records to add, as one part of StoreData.save_together."""

    collection: str
    records: Sequence[Mapping[str, Any]]


@dataclass(frozen=True)
class Change:
    """A change to every matching record. If `required`, nothing is saved unless one matches."""

    collection: str
    query: Mapping[str, Any]
    update: Mapping[str, Any]
    required: bool = False


@dataclass(frozen=True)
class Tell:
    """Asks the worker to send a message about a step of an order. It holds no personal detail."""

    order_id: UUID
    step: str


@dataclass(frozen=True)
class TellPeople:
    """Asks the worker to tell the owner, and helpers for orders, about a new order.

    It comes after the order in the same change. Whoever does not want it gets nothing.
    """

    order_id: UUID
    at: datetime


@dataclass(frozen=True)
class TellStock:
    """Asks the worker to look whether something is running out. At most one email a day."""


@dataclass(frozen=True)
class StoreChange:
    """A change to the store's own record. Nothing is saved unless the store is as in `when`."""

    fields: Mapping[str, Any]
    when: Mapping[str, Any] = field(default_factory=dict)


class NoRoom(Exception):
    """No server can take one more store. Nothing was changed."""


class LimitReached(Exception):
    """An owner has used all of something. Nothing was saved."""

    def __init__(self, what: str, limit: int) -> None:
        super().__init__(what)
        self.what, self.limit = what, limit


@dataclass(frozen=True)
class Take:
    """Takes a share of what an owner may use in this month. Nothing is saved if it is not left."""

    account_id: UUID
    month: str
    amounts: Mapping[str, int]
    limits: Mapping[str, int]
    publishes: bool = False  # the store will be online, which is limited too


@dataclass(frozen=True)
class Hold:
    """Takes the price of work from the owner's credits. Without enough, or without a running plan,
    nothing is saved. The price can be 0."""

    account_id: UUID
    amount: int
    job_id: UUID
    work: str
    by: UUID


@dataclass(frozen=True)
class Room:
    """The place of the store on a server (010). "kept" is for half an hour, "used" for as long as
    it is online, and "gone" gives back one that was only kept. Raises NoRoom."""

    state: Literal["kept", "used", "gone"]
    most: int  # places on the main server


@dataclass(frozen=True)
class Remove:
    """Deletes every matching record of the store, as one part of StoreData.save_together."""

    collection: str
    query: Mapping[str, Any]


@dataclass(frozen=True)
class Numbered:
    """A record that gets the store's next number, so that none is left out or given twice."""

    collection: Literal["receipts"]
    record: Mapping[str, Any]


Part = (
    Insert
    | Change
    | Remove
    | Numbered
    | StoreChange
    | Take
    | Hold
    | Room
    | Tell
    | TellPeople
    | TellStock
)
# Everything else about a store is decided when it is created.
_STORE_FIELDS = frozenset(
    {
        "status",
        "current_version_id",
        "live_deployment_id",
        "public_access",
        "testing_until",
        "language",
        "listed",
        "real",
        "closed_for",
        "way",
        "look",
        "photos_allowed",
        "photos_to_ai",
    }
)
Reason = Literal["owner", "operator", "deletion", "contact", "unpaid"]
# A store is closed for as long as there is a reason. Older ones do not have the list.
_NOT_CLOSED = {"closed_for.0": {"$exists": False}}
# A store that everybody can open.
_OPEN: Record = {
    "public_access": True,
    "status": "live",
    "public_name": {"$type": "string"},
    **_NOT_CLOSED,
}


class UnknownZone(Exception):
    """The database does not know this time zone."""


@dataclass(frozen=True)
class Days:
    today: str  # such as 2026-12-27
    first: datetime  # when the first day of the period began
    before: datetime  # when the same number of days before it began


class StoreData:
    """Reads and writes the records of exactly one store."""

    def __init__(self, database: Database, store_id: UUID) -> None:
        if not isinstance(store_id, UUID):
            raise UnsafeQuery("A store is required.")
        self._database = database
        self._store_id = store_id
        # What its owner may use. Set where a request begins. None means that nothing is limited.
        self.allowance: Any = None
        # The owner, and whoever looks now. For saying who did what.
        self.people: tuple[UUID, UUID] | None = None

    @property
    def store_id(self) -> UUID:
        return self._store_id

    def _collection(self, name: str) -> AsyncCollection[Record]:
        if name not in STORE_COLLECTIONS:
            raise UnsafeQuery(f"{name} is not a store collection.")
        return self._database[name]

    def _only_mine(self, query: Mapping[str, Any]) -> Record:
        # $and, so that nothing inside the query can replace the store condition.
        return {"$and": [{"store_id": self._store_id}, dict(query)]}

    @property
    def rules(self) -> "RuleData":
        """What may be sold. It holds for all stores."""
        return RuleData(self._database)

    @property
    def rates(self) -> "RateData":
        """What money is worth. The same for all stores."""
        return RateData(self._database)

    async def rename(self, name: str, earlier: set[str]) -> None:
        """How the store is called in its owner's list. Only if nobody chose another name there."""
        about = await self.about()
        same = {"_id": about["workspace_id"], "name": {"$in": list(earlier)}}
        await self._database["workspaces"].update_one(same, {"$set": {"name": name}})

    async def is_example(self) -> bool:
        """Whether the operator shows this store to people who think about paying (008)."""
        found = await self._database["settings"].find_one({"_id": "owners"}, {"example": 1}) or {}
        return found.get("example") == self._store_id

    async def about(self) -> Record:
        """The store's own record: its public ID, status, and current version."""
        store = await self._database["stores"].find_one({"_id": self._store_id})
        if store is None:
            raise UnsafeQuery("There is no such store.")
        return store

    async def find_one(self, collection: str, query: Mapping[str, Any]) -> Record | None:
        return await self._collection(collection).find_one(self._only_mine(query))

    async def find(
        self,
        collection: str,
        query: Mapping[str, Any],
        *,
        sort: Sequence[tuple[str, int]] = (("_id", 1),),
        limit: int = 100,
    ) -> list[Record]:
        cursor = self._collection(collection).find(self._only_mine(query))
        return await cursor.sort(list(sort)).limit(limit).to_list()

    async def insert(
        self,
        collection: str,
        record: Mapping[str, Any],
        *,
        event: Mapping[str, Any] | None = None,
        first: tuple[Mapping[str, Any], Mapping[str, Any]] | None = None,
        only_with: tuple[str, Mapping[str, Any], Mapping[str, Any]] | None = None,
    ) -> None:
        """An `event` is saved with the record, or neither is saved.

        `first` is a change (query, update) to the other records of the collection, made in the
        same way. `only_with` works as in update_one.
        """
        if first is not None:
            self._check_update(first[1])
        if record.get("store_id", self._store_id) != self._store_id:
            raise UnsafeQuery("The record belongs to another store.")
        target = self._collection(collection)

        async def work(session: AsyncClientSession | None = None) -> None:
            await self._change_other(only_with, session)
            if first is not None:
                await target.update_many(self._only_mine(first[0]), first[1], session=session)
            await target.insert_one({**record, "store_id": self._store_id}, session=session)
            if event is not None:
                await self._add_event(event, session)

        try:
            alone = event is None and first is None and only_with is None
            await (work() if alone else _together(self._database, work))
        except DuplicateKeyError as exc:
            raise DuplicateRecord(collection) from exc

    async def update_one(
        self,
        collection: str,
        query: Mapping[str, Any],
        update: Mapping[str, Any],
        *,
        event: Mapping[str, Any] | None = None,
        only_with: tuple[str, Mapping[str, Any], Mapping[str, Any]] | None = None,
    ) -> Record | None:
        """Returns the record after the change, or None if this store has no match.

        An `event` is saved with the change, and only if there was a match. `only_with` is a
        second change (collection, query, update) that must find its record, or neither is saved.
        """
        self._check_update(update)
        target = self._collection(collection)

        async def work(session: AsyncClientSession | None = None) -> Record | None:
            await self._change_other(only_with, session)
            found = await target.find_one_and_update(
                self._only_mine(query),
                update,
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if found is not None and event is not None:
                await self._add_event(event, session)
            return found

        try:
            alone = event is None and only_with is None
            return await (work() if alone else _together(self._database, work))
        except DuplicateKeyError as exc:
            raise DuplicateRecord(collection) from exc

    async def save_together(self, *parts: Part) -> None:
        """Saves every part, in order, or none of them."""
        for part in parts:
            if isinstance(part, Change):
                self._check_update(part.update)
            elif isinstance(part, StoreChange):
                if not part.fields.keys() | part.when.keys() <= _STORE_FIELDS:
                    raise UnsafeQuery("This part of a store cannot be changed.")
            elif isinstance(part, Insert) and any(
                r.get("store_id", self._store_id) != self._store_id for r in part.records
            ):
                raise UnsafeQuery("The record belongs to another store.")

        usage = UsageData(self._database)
        for part in parts:
            if isinstance(part, Take):
                await usage.begin(part.account_id, part.month)

        async def work(session: AsyncClientSession) -> None:
            for part in parts:
                if isinstance(part, Take):
                    await usage.take(part, self._store_id, session)
                    continue
                if isinstance(part, Hold):
                    await CreditData(self._database).hold(part, self._store_id, session)
                    continue
                if isinstance(part, Room):
                    places, now = PlaceData(self._database), datetime.now(UTC)
                    if part.state == "gone":
                        await places.free(self._store_id, session, only_kept=True)
                    else:
                        kept = part.state == "kept"
                        await places.take(self._store_id, part.most, now, session, kept=kept)
                    continue
                if isinstance(part, Tell):
                    await self._database["messages"].insert_one(
                        self._message(part), session=session
                    )
                    continue
                if isinstance(part, TellStock):
                    await self._tell_stock(session)
                    continue
                if isinstance(part, TellPeople):
                    await self._tell_people(part, session)
                    continue
                if isinstance(part, StoreChange):
                    result = await self._database["stores"].update_one(
                        {**part.when, "_id": self._store_id},
                        {"$set": dict(part.fields)},
                        session=session,
                    )
                    if result.matched_count == 0:
                        raise ConditionFailed("stores")
                    continue
                target = self._collection(part.collection)
                if isinstance(part, Numbered):
                    store = await self._database["stores"].find_one_and_update(
                        {"_id": self._store_id},
                        {"$inc": {part.collection: 1}},
                        return_document=ReturnDocument.AFTER,
                        session=session,
                    )
                    if store is None:
                        raise ConditionFailed("stores")
                    await target.insert_one(
                        {
                            **part.record,
                            "number": store[part.collection],
                            "store_id": self._store_id,
                        },
                        session=session,
                    )
                elif isinstance(part, Remove):
                    await target.delete_many(self._only_mine(part.query), session=session)
                elif isinstance(part, Change):
                    result = await target.update_many(
                        self._only_mine(part.query), part.update, session=session
                    )
                    if part.required and result.matched_count == 0:
                        raise ConditionFailed(part.collection)
                elif part.records:
                    mine = [{**record, "store_id": self._store_id} for record in part.records]
                    await target.insert_many(mine, session=session)

        try:
            await _together(self._database, work)
        except (DuplicateKeyError, BulkWriteError) as exc:
            if isinstance(exc, BulkWriteError) and not _only_duplicates(exc):
                raise
            raise DuplicateRecord("save_together") from exc

    async def _tell_people(self, part: TellPeople, session: AsyncClientSession) -> None:
        """One message for each person. From the 11th order of an hour, one for the rest of it."""
        hour = part.at.replace(minute=0, second=0, microsecond=0)
        real = self._only_mine({"is_test": False, "created_at": {"$gte": hour}})
        orders = await self._database["orders"].count_documents(real, session=session)
        now, messages = datetime.now(UTC), self._database["messages"]
        for person in await MailChoiceData(self._database).people(self._store_id, session):
            about = {"on_store": self._store_id, "user_id": person}
            if orders <= ALONE:
                kind, more = "new_order", {"order_id": part.order_id}
                new = {"_id": uuid4(), "kind": kind, **about, **more, **_waits(kind, now)}
                await messages.insert_one(new, session=session)
                continue
            once = f"orders/{self._store_id}/{person}/{hour:%Y%m%d%H}"
            rest = {"_id": uuid4(), "kind": "new_orders", **about, **_waits("new_orders", now)}
            rest["next_at"] = hour + timedelta(hours=1)
            await messages.update_one(
                {"once": once}, {"$setOnInsert": rest}, upsert=True, session=session
            )

    async def tell_reader(self, kind: str, reader_id: UUID) -> None:
        about = {"on_store": self._store_id, "reader_id": reader_id}
        new = {"_id": uuid4(), "kind": kind, **about, **_waits(kind, datetime.now(UTC))}
        await self._database["messages"].insert_one(new)

    async def _tell_stock(self, session: AsyncClientSession) -> None:
        """A little later, so that several orders come together. If today's email went out already,
        the next one looks again tomorrow morning."""
        now, messages = datetime.now(UTC), self._database["messages"]
        tomorrow = now.replace(hour=5, minute=0, second=0, microsecond=0) + timedelta(days=1)
        for person in await MailChoiceData(self._database).people(self._store_id, session, "stock"):
            once = f"stock/{self._store_id}/{person}"
            today = f"{once}/{now:%Y%m%d}"
            query = {"once": today, "state": {"$ne": "waiting"}}
            told = await messages.find_one(query, {"_id": 1}, session=session)
            day, at = (tomorrow, tomorrow) if told else (now, now + STOCK_WAITS)
            new = {"_id": uuid4(), "kind": "stock", "on_store": self._store_id, "user_id": person}
            await messages.update_one(
                {"once": f"{once}/{day:%Y%m%d}"},
                {"$setOnInsert": {**new, **_waits("stock", now), "next_at": at}},
                upsert=True,
                session=session,
            )

    def _message(self, part: Tell) -> Record:
        now = datetime.now(UTC)
        return {
            "_id": uuid4(),
            "kind": "order_step",
            "order_id": part.order_id,
            "on_store": self._store_id,
            "step": part.step,
            **_waits("order_step", now),
        }

    async def _change_other(
        self,
        change: tuple[str, Mapping[str, Any], Mapping[str, Any]] | None,
        session: AsyncClientSession | None,
    ) -> None:
        if change is None:
            return
        collection, query, update = change
        self._check_update(update)
        result = await self._collection(collection).update_one(
            self._only_mine(query), update, session=session
        )
        if result.matched_count == 0:
            raise ConditionFailed(collection)

    @staticmethod
    def _check_update(update: Mapping[str, Any]) -> None:
        if not isinstance(update, Mapping) or not update or any(k[0] != "$" for k in update):
            raise UnsafeQuery("Use update operators such as $set.")
        if any("store_id" in fields or "store_id" in fields.values() for fields in update.values()):
            raise UnsafeQuery("A record cannot move to another store.")

    async def used(self, name: str, allowance: Any, month: str) -> int:
        found = await self._database["usage"].find_one(
            {"account_id": allowance.account_id, "month": month}
        )
        return int(found[name]) if found else 0

    async def settle(self, job_id: UUID) -> None:
        """Gives back what a finished job took and did not use. Safe to repeat."""
        job = await self.find_one("jobs", {"_id": job_id, "settled": False})
        if job:
            await UsageData(self._database).settle(job)
        try:
            await CostData(self._database).write(await self.find_one("jobs", {"_id": job_id}))
        except Exception:  # the work is done, and the worker writes it within an hour
            logger.exception("could not write down what work cost", extra={"job_id": job_id})

    async def forget_progress(self, job_id: UUID) -> None:
        """Deletes the workflow checkpoints of this store's job, once it has finished."""
        finished = {"$in": ["succeeded", "failed", "cancelled"]}
        if await self.find_one("jobs", {"_id": job_id, "status": finished}):
            for name in ("checkpoints", "checkpoint_writes"):
                await self._database[name].delete_many({"thread_id": str(job_id)})

    async def _add_event(
        self, event: Mapping[str, Any], session: AsyncClientSession | None
    ) -> None:
        if event.get("store_id", self._store_id) != self._store_id:
            raise UnsafeQuery("The event belongs to another store.")
        await self._database["events"].insert_one(
            {**event, "store_id": self._store_id}, session=session
        )

    async def delete(self, collection: str, query: Mapping[str, Any]) -> int:
        result = await self._collection(collection).delete_many(self._only_mine(query))
        return result.deleted_count

    async def aggregate(
        self, collection: str, pipeline: Sequence[Mapping[str, Any]]
    ) -> list[Record]:
        if _uses(pipeline, _FORBIDDEN_STAGES):
            raise UnsafeQuery("This aggregation could read another store.")
        cursor = await self._collection(collection).aggregate(
            [{"$match": {"store_id": self._store_id}}, *pipeline]
        )
        return await cursor.to_list()

    async def days(self, now: datetime, zone: str, count: int) -> Days:
        """The last `count` days where the owner is. Today is the last one.

        The database knows the rules of every zone, also where the clocks change."""
        today = {"$dateTrunc": {"date": now, "unit": "day", "timezone": zone}}

        def back(amount: int) -> Record:
            given = {"startDate": today, "unit": "day", "amount": amount, "timezone": zone}
            return {"$dateSubtract": given}

        fields = {
            "today": {"$dateToString": {"date": now, "format": "%Y-%m-%d", "timezone": zone}},
            "first": back(count - 1),
            "before": back(2 * count - 1),
        }
        try:
            # Each store has a brief, so there is always one record to answer from.
            [found] = await self.aggregate("briefs", [{"$limit": 1}, {"$project": fields}])
        except OperationFailure as exc:
            if exc.code == 40485:  # unrecognized time zone identifier
                raise UnknownZone(zone) from None
            raise
        return Days(found["today"], found["first"], found["before"])


def _only_duplicates(error: BulkWriteError) -> bool:
    problems = (error.details or {}).get("writeErrors", [])
    return bool(problems) and all(problem.get("code") == 11000 for problem in problems)


_WITH_STORE: list[Record] = [
    {
        "$lookup": {
            "from": "stores",
            "localField": "_id",
            "foreignField": "workspace_id",
            "as": "store",
        }
    },
    {"$unwind": "$store"},
    # When it will be deleted, by itself or together with its owner's account.
    {
        "$lookup": {
            "from": "deletions",
            "let": {"subjects": ["$store._id", "$owner_id"]},
            "pipeline": [
                {"$match": {"state": "waiting", "$expr": {"$in": ["$subject_id", "$$subjects"]}}},
                {"$sort": {"due_at": 1}},
                {"$limit": 1},
            ],
            "as": "deletion",
        }
    },
    {"$set": {"delete_at": {"$first": "$deletion.due_at"}}},
    {"$unset": "deletion"},
]


_HOSTED = ("building", "status_unknown", "verifying", "live")


class AccountData:
    """Accounts, sessions, and finding a user's own workspaces, before any store is known."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def has_version(self, workspace_id: UUID) -> bool:
        """Whether this workspace has a store that can be shown to its owner."""
        store = await self._database["stores"].find_one({"workspace_id": workspace_id}, {"_id": 1})
        if store is None:
            return False
        query = {"store_id": store["_id"]}
        return any(
            [
                await self._database[name].find_one({**query, **more}, {"_id": 1}) is not None
                for name, more in (("store_versions", {}), ("change_requests", {"status": "ready"}))
            ]
        )

    async def create_user(self, user: Record) -> None:
        try:
            await self._database["users"].insert_one(user)
        except DuplicateKeyError as exc:
            raise DuplicateRecord("users") from exc

    async def about_user(self, user_id: UUID) -> Record | None:
        return await self._database["users"].find_one({"_id": user_id}, {"password_hash": 0})

    async def find_user_by_email(self, email: str) -> Record | None:
        return await self._database["users"].find_one({"email": email})

    async def create_session(self, session: Record) -> None:
        await self._database["sessions"].insert_one(session)

    async def find_session_user(self, token_hash: bytes, now: datetime) -> Record | None:
        """The signed-in user without the password hash, or None if the session has ended."""
        session = await self._database["sessions"].find_one(
            {"token_hash": token_hash, "expires_at": {"$gt": now}}
        )
        if session is None:
            return None
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if session.get("seen_on") != today:  # at most one change a day
            await self._database["sessions"].update_one(
                {"_id": session["_id"]}, {"$set": {"seen_on": today}}
            )
        return await self._database["users"].find_one(
            {"_id": session["user_id"]}, {"password_hash": 0}
        )

    async def sessions_of(self, user_id: UUID, now: datetime) -> list[Record]:
        query = {"user_id": user_id, "expires_at": {"$gt": now}}
        found = self._database["sessions"].find(query).sort("created_at", -1).limit(100)
        return await found.to_list()

    async def end_one_session(self, user_id: UUID, session_id: UUID) -> bool:
        ended = await self._database["sessions"].delete_one({"_id": session_id, "user_id": user_id})
        return ended.deleted_count == 1

    async def begin_second_step(self, user_id: UUID, number: bytes) -> bool:
        """Not on yet. False if it is on already."""
        fresh = {"number": number, "spare": [], "last_step": 0}
        changed = await self._database["users"].update_one(
            {"_id": user_id, "second_step.on_since": {"$exists": False}},
            {"$set": {"second_step": fresh}},
        )
        return changed.matched_count == 1

    async def finish_second_step(
        self, user_id: UUID, number: bytes, step: int, spare: list[bytes], keep: bytes
    ) -> bool:
        """Switches it on, and ends all sessions except the one to `keep`."""
        done = {"number": number, "spare": spare, "last_step": step, "on_since": datetime.now(UTC)}
        changed = await self._database["users"].update_one(
            {
                "_id": user_id,
                "second_step.number": number,
                "second_step.on_since": {"$exists": False},
            },
            {"$set": {"second_step": done}},
        )
        if changed.matched_count != 1:
            return False
        others = {"user_id": user_id, "token_hash": {"$ne": keep}}
        await self._database["sessions"].delete_many(others)
        return True

    async def use_step(self, user_id: UUID, step: int) -> bool:
        """False if this code, or a later one, was used already."""
        changed = await self._database["users"].update_one(
            {
                "_id": user_id,
                "second_step.on_since": {"$exists": True},
                "second_step.last_step": {"$lt": step},
            },
            {"$set": {"second_step.last_step": step}},
        )
        return changed.modified_count == 1

    async def use_spare(self, user_id: UUID, spare: bytes) -> bool:
        changed = await self._database["users"].update_one(
            {"_id": user_id, "second_step.spare": spare}, {"$pull": {"second_step.spare": spare}}
        )
        return changed.modified_count == 1

    async def set_spare(self, user_id: UUID, spare: list[bytes]) -> None:
        await self._database["users"].update_one(
            {"_id": user_id, "second_step.on_since": {"$exists": True}},
            {"$set": {"second_step.spare": spare}},
        )

    async def end_second_step(self, user_id: UUID) -> bool:
        """False if it was not on."""
        changed = await self._database["users"].update_one(
            {"_id": user_id, "second_step.on_since": {"$exists": True}},
            {"$unset": {"second_step": ""}},
        )
        return changed.modified_count == 1

    async def delete_session(self, token_hash: bytes) -> None:
        await self._database["sessions"].delete_one({"token_hash": token_hash})

    async def create_workspace(
        self, workspace: Record, store: Record, brief: Record, within: Take | None = None
    ) -> None:
        """Saves all three or none, so a workspace always has its store and brief."""
        if within:
            await UsageData(self._database).begin(within.account_id, within.month)

        async def work(session: AsyncClientSession) -> None:
            if within:
                await UsageData(self._database).take(within, store["_id"], session)
                mine = {"owner_id": within.account_id}
                count = await self._database["workspaces"].count_documents(mine, session=session)
                if count >= within.limits["stores"]:
                    raise LimitReached("stores", within.limits["stores"])
            await self._database["workspaces"].insert_one(workspace, session=session)
            await self._database["stores"].insert_one(store, session=session)
            await self._database["briefs"].insert_one(brief, session=session)

        await _together(self._database, work)

    async def list_workspaces(self, owner_id: UUID) -> list[Record]:
        """The owner's workspaces, newest first, each with its store and submission date."""
        cursor = await self._database["workspaces"].aggregate(
            [
                {"$match": {"owner_id": owner_id}},
                {"$sort": {"created_at": -1, "_id": 1}},
                *_WITH_STORE,
                {
                    "$lookup": {
                        "from": "briefs",
                        "localField": "store._id",
                        "foreignField": "store_id",
                        "pipeline": [{"$project": {"submitted_at": 1}}],
                        "as": "brief",
                    }
                },
                {"$set": {"brief": {"$first": "$brief"}}},
            ]
        )
        return await cursor.to_list()

    async def on_lost_servers(self, store_ids: list[UUID]) -> set[UUID]:
        """Those that shoppers cannot open now, because their server is gone (010, FR-922)."""
        lost = await self._database["servers"].distinct("_id", {"state": "lost"})
        if not lost:
            return set()
        there = {"_id": {"$in": store_ids}, "server_id": {"$in": lost}, "state": "used"}
        return set(await self._database["places"].distinct("_id", there))

    async def other_stores(self, owner_id: UUID, but: UUID | None = None) -> list[Record]:
        """The other stores of this owner, the newest first: `contact`, `selling`, and `brief`.

        Only for filling in what this same person has said already (009).
        """
        spaces = self._database["workspaces"].find({"owner_id": owner_id}, {"_id": 1})
        ids = [one["_id"] for one in await spaces.sort("created_at", -1).limit(20).to_list()]
        query = {"workspace_id": {"$in": ids}, "_id": {"$ne": but}}
        stores = {
            one["workspace_id"]: one for one in await self._database["stores"].find(query).to_list()
        }
        mine = {"store_id": {"$in": [one["_id"] for one in stores.values()]}}
        selling = {
            one["store_id"]: one for one in await self._database["selling"].find(mine).to_list()
        }
        briefs = {
            one["store_id"]: one for one in await self._database["briefs"].find(mine).to_list()
        }
        return [
            {
                "contact": stores[one].get("contact"),
                "selling": selling.get(stores[one]["_id"], {}),
                "brief": briefs.get(stores[one]["_id"], {}),
            }
            for one in ids
            if one in stores
        ]

    async def find_workspace(self, workspace_id: UUID, owner_id: UUID) -> Record | None:
        """The workspace with its store, only if this user owns it."""
        cursor = await self._database["workspaces"].aggregate(
            [{"$match": {"_id": workspace_id, "owner_id": owner_id}}, *_WITH_STORE]
        )
        found = await cursor.to_list()
        return found[0] if found else None

    async def find_helped(self, workspace_id: UUID, user_id: UUID) -> Record | None:
        """The workspace with its store, if this user helps there. `helper` says with what."""
        cursor = await self._database["workspaces"].aggregate(
            [{"$match": {"_id": workspace_id}}, *_WITH_STORE]
        )
        found = await cursor.to_list()
        if not found:
            return None
        mine = {"store_id": found[0]["store"]["_id"], "user_id": user_id, "state": "works"}
        helper = await self._database["helpers"].find_one(mine)
        return {**found[0], "helper": helper} if helper else None

    async def list_helped(self, user_id: UUID) -> list[Record]:
        """The workspaces in which this user helps, the newest first."""
        helpers = self._database["helpers"].find({"user_id": user_id, "state": "works"})
        by_store = {one["store_id"]: one for one in await helpers.to_list()}
        if not by_store:
            return []
        ids = {"_id": {"$in": list(by_store)}}
        stores = await self._database["stores"].find(ids, {"workspace_id": 1}).to_list()
        cursor = await self._database["workspaces"].aggregate(
            [
                {"$match": {"_id": {"$in": [one["workspace_id"] for one in stores]}}},
                {"$sort": {"created_at": -1, "_id": 1}},
                *_WITH_STORE,
            ]
        )
        found = await cursor.to_list()
        return [{**one, "helper": by_store[one["store"]["_id"]]} for one in found]

    def open_store(self, workspace: Record) -> StoreData:
        """Takes a record from find_workspace or find_helped, which have checked the person."""
        return StoreData(self._database, workspace["store"]["_id"])

    async def count_attempt(self, key: bytes, expires_at: datetime) -> int:
        """Counts one attempt and returns the total, safely under simultaneous requests."""
        for _ in range(2):
            try:
                record = await self._database["rate_limits"].find_one_and_update(
                    {"_id": key},
                    {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": expires_at}},
                    upsert=True,
                    return_document=ReturnDocument.AFTER,
                )
                return int(record["count"]) if record else 1
            except DuplicateKeyError:
                continue  # another request created it first
        raise RuntimeError("could not count the attempt")


LinkKind = Literal["confirm", "password", "new_email", "invite", "join", "delete_store"]
Language = Literal["en", "so"]


STOCK_WAITS = timedelta(minutes=10)
ALONE = 10  # emails about single orders in an hour, for each person. The others come together.
MESSAGE_WAITS = timedelta(days=10)  # the sender gives up much earlier. This is the last net.
NEWS_WAITS = timedelta(days=44)
MESSAGE_KNOWN = timedelta(days=30)  # that it was sent, and never to whom


def _waits(kind: str, now: datetime) -> Record:
    """What every new message has. Raises KeyError for a kind that nobody has described."""
    lasts = NEWS_WAITS if kind == "news" else MESSAGE_WAITS
    return {
        "rank": MESSAGE_KINDS[kind].rank,
        "state": "waiting",
        "tries": 0,
        "created_at": now,
        "next_at": now,
        "over_at": now + lasts,
    }


class AccessData:
    """One-time links, messages to owners, and changes to how somebody signs in."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def user(self, query: Mapping[str, Any]) -> Record | None:
        return await self._database["users"].find_one(dict(query), {"password_hash": 0})

    async def add_link(self, link: Record) -> None:
        """A new link ends the earlier ones of the same kind for the same person.

        Not those of the same message: if it is sent again because an answer got lost, the link
        that did arrive must still work (013, FR-1205).
        """
        whose: Record = (
            {"user_id": link["user_id"]} if "user_id" in link else {"email": link["email"]}
        )
        if "on_store" in link:  # each store has its own
            whose["on_store"] = link["on_store"]
        if "message_id" in link:
            whose["message_id"] = {"$ne": link["message_id"]}

        async def work(session: AsyncClientSession) -> None:
            links = self._database["links"]
            await links.delete_many({**whose, "kind": link["kind"]}, session=session)
            await links.insert_one(link, session=session)

        await _together(self._database, work)

    async def find_link(self, token_hash: bytes, now: datetime) -> Record | None:
        """A link that can still be used."""
        link = await self._database["links"].find_one(_usable(token_hash, now))
        if link and "user_id" in link:
            user = await self.user({"_id": link["user_id"]})
            if user is None or (link["kind"] == "confirm" and user["email"] != link["email"]):
                return None
        return link

    async def use_link(
        self, token_hash: bytes, now: datetime, password_hash: str | None = None
    ) -> Record | None:
        """Uses it once, together with what it is for. None if it is over.

        The answer also has the address that the account had before, as `old_email`."""

        async def work(session: AsyncClientSession) -> Record | None:
            link = await self._take(token_hash, now, session)
            if link is None or "user_id" not in link:
                await session.abort_transaction()
                return None
            who: Record = {"_id": link["user_id"]}
            change: Record = {"confirmed_at": now}
            if link["kind"] == "confirm":
                who["email"] = link["email"]  # not if the address changed since
            elif link["kind"] == "join":
                # Only with the password that was checked, not one that came a moment later.
                who |= {"waiting": True, "password_hash": password_hash}
            elif link["kind"] == "new_email":
                await self._free_address(link["email"], session)
                change |= {"email": link["email"], "email_changed_at": now}
            else:
                assert password_hash  # noqa: S101 (the caller asks for it first)
                change = {"password_hash": password_hash}
            old = await self._database["users"].find_one_and_update(
                who, {"$set": change}, session=session
            )
            if old is None:
                await session.abort_transaction()
                return None
            if old.get("waiting"):  # a link from the mailbox is what it waited for
                await self._database["users"].update_one(
                    {"_id": old["_id"]},
                    {"$set": {"confirmed_at": now}, "$unset": {"waiting": 1}},
                    session=session,
                )
            if link["kind"] == "password":
                await self._end_access(old["_id"], None, session)
            elif link["kind"] == "new_email":
                await self._end_links(old["_id"], session)
            return {**link, "old_email": old["email"]}

        try:
            return await _together(self._database, work)
        except DuplicateKeyError:
            return None  # somebody else has this address now

    async def _take(
        self, token_hash: bytes, now: datetime, session: AsyncClientSession
    ) -> Record | None:
        return await self._database["links"].find_one_and_update(
            _usable(token_hash, now), {"$set": {"used_at": now}}, session=session
        )

    async def _free_address(self, email: str, session: AsyncClientSession) -> None:
        """An account that nobody has confirmed must not keep the real person out."""
        query = {"email": email, "waiting": True}
        user = await self._database["users"].find_one_and_delete(query, session=session)
        if user:
            for name in ("links", "messages"):
                await self._database[name].delete_many({"user_id": user["_id"]}, session=session)

    async def _end_links(self, user_id: UUID, session: AsyncClientSession) -> None:
        open_ones = {"user_id": user_id, "used_at": {"$exists": False}}
        await self._database["links"].delete_many(open_ones, session=session)

    async def _end_access(
        self, user_id: UUID, keep: bytes | None, session: AsyncClientSession
    ) -> None:
        await self._end_links(user_id, session)
        others: Record = {"user_id": user_id}
        if keep:
            others["token_hash"] = {"$ne": keep}
        await self._database["sessions"].delete_many(others, session=session)

    async def set_password(self, user_id: UUID, password_hash: str, keep: bytes) -> None:
        """Ends all sessions except the one to `keep`, and all open links."""

        async def work(session: AsyncClientSession) -> None:
            change = {"$set": {"password_hash": password_hash}}
            await self._database["users"].update_one({"_id": user_id}, change, session=session)
            await self._end_access(user_id, keep, session)

        await _together(self._database, work)

    async def end_sessions(self, user_id: UUID) -> None:
        await self._database["sessions"].delete_many({"user_id": user_id})

    async def end_all_access(self) -> int:
        """After a leak: every session and every open link ends. Returns how many sessions."""
        await self._database["links"].delete_many({})
        return (await self._database["sessions"].delete_many({})).deleted_count

    async def set_language(self, user_id: UUID, language: Language) -> None:
        change = {"$set": {"language": language}}
        await self._database["users"].update_one({"_id": user_id}, change)

    async def create_invited(self, user: Record, token_hash: bytes, now: datetime) -> bool:
        """Makes the account and uses the invitation. False if it is over."""

        async def work(session: AsyncClientSession) -> bool:
            if await self._take(token_hash, now, session) is None:
                await session.abort_transaction()
                return False
            await self._free_address(user["email"], session)
            await self._database["users"].insert_one(user, session=session)
            return True

        try:
            return await _together(self._database, work)
        except DuplicateKeyError as exc:
            raise DuplicateRecord("users") from exc

    async def tell(
        self,
        kind: str,
        email: str,
        user_id: UUID | None = None,
        on_store: UUID | None = None,
    ) -> None:
        """Asks the worker to send a message."""
        now = datetime.now(UTC)
        message: Record = {"_id": uuid4(), "kind": kind, "email": email, **_waits(kind, now)}
        if user_id:
            message["user_id"] = user_id
        if on_store:
            message["on_store"] = on_store
        await self._database["messages"].insert_one(message)

    async def store_name(self, store_id: UUID) -> str | None:
        """As its owner knows it. None if the store is gone."""
        store = await self._database["stores"].find_one({"_id": store_id})
        if store is None:
            return None
        brand = await self._database["brand_profiles"].find_one(
            {"store_id": store_id}, sort=[("revision", -1)]
        )
        if brand:
            return str(brand["name"])
        space = await self._database["workspaces"].find_one({"_id": store["workspace_id"]})
        return str(space["name"]) if space else None

    async def store_seen_by_operator(self, store_id: UUID) -> str | None:
        """Its address and its owner. Never its name, which needs a reason (FR-333)."""
        store = await self._database["stores"].find_one(
            {"_id": store_id}, {"public_name": 1, "workspace_id": 1}
        )
        if store is None:
            return None
        space = await self._database["workspaces"].find_one({"_id": store["workspace_id"]})
        owner = space and await self._database["users"].find_one(
            {"_id": space["owner_id"]}, {"email": 1}
        )
        about = (store.get("public_name", "never online"), owner["email"] if owner else None)
        return " · ".join(one for one in about if one)

    async def workspace_of(self, store_id: UUID) -> UUID | None:
        store = await self._database["stores"].find_one({"_id": store_id}, {"workspace_id": 1})
        return store["workspace_id"] if store else None

    async def tell_operator(self, kind: str, email: str) -> None:
        """Nobody is told while the operator has no account."""
        if email and (operator := await self.user({"email": email})):
            await self.tell(kind, email, operator["_id"])

    async def tell_owner_of(self, kind: str, store_id: UUID) -> None:
        """To whoever owns this store now."""
        workspace_id = await self.workspace_of(store_id)
        workspace = workspace_id and await self._database["workspaces"].find_one(
            {"_id": workspace_id}, {"owner_id": 1}
        )
        if workspace and (user := await self.user({"_id": workspace["owner_id"]})):
            await self.tell(kind, user["email"], user["_id"], store_id)

    async def asks_for_power(self, account_id: UUID, now: datetime, old: datetime) -> bool:
        """True if the operator should read it. Not every time that somebody presses."""
        new = {"$or": [{"asked_power": {"$exists": False}}, {"asked_power": {"$lte": old}}]}
        found = await self._database["users"].update_one(
            {"_id": account_id, **new}, {"$set": {"asked_power": now}}
        )
        return found.matched_count == 1

    async def who_asked_for_power(self) -> list[Record]:
        """Those who have it now have what they wanted."""
        asked = {"asked_power": {"$exists": True}, "plan.reserved": {"$exists": False}}
        found = self._database["users"].find(asked, {"email": 1, "asked_power": 1})
        newest = await found.sort("asked_power", -1).limit(50).to_list()
        return [{"email": one["email"], "at": one["asked_power"]} for one in newest]

    async def owners_of_busy_stores(
        self, since: datetime, least: int, told_before: datetime, now: datetime
    ) -> list[UUID]:
        """Stores where people had to wait in so many minutes, and whose owners were not told for a
        while. They are marked as told (015, Story 4)."""
        found = await self._database["store_loads"].aggregate(
            [
                {"$match": {"minute": {"$gte": since}, "waited": {"$gt": 0}}},
                {"$group": {"_id": "$store_id", "count": {"$sum": 1}}},
                {"$match": {"count": {"$gte": least}}},
            ]
        )
        new = {"$or": [{"told_busy": {"$exists": False}}, {"told_busy": {"$lte": told_before}}]}
        stores = []
        for one in await found.to_list():
            here = {"_id": one["_id"], "reserved_at": {"$exists": False}, **new}
            told = {"$set": {"told_busy": now}}
            if (await self._database["stores"].update_one(here, told)).matched_count:
                stores.append(one["_id"])
        return stores

    async def deletion_of(self, store_id: UUID) -> Record | None:
        """The newest request to delete this store."""
        newest = [("requested_at", -1)]
        return await self._database["deletions"].find_one({"subject_id": store_id}, sort=newest)

    @property
    def mail(self) -> "MailData":
        return MailData(self._database)

    async def next_message(
        self, now: datetime, again_at: datetime, least_urgent: int = 4
    ) -> Record | None:
        """Takes the most urgent one that is due, and of those the oldest.

        It is due again if nobody says how it went. From now on it could have been sent, so
        `unclear_since` is kept. The answer says how that was before.
        """
        before = await self._database["messages"].find_one_and_update(
            {
                "state": "waiting",
                "next_at": {"$lte": now},
                "rank": {"$not": {"$gt": least_urgent}},
            },
            [
                {
                    "$set": {
                        "tries": {"$add": ["$tries", 1]},
                        "next_at": again_at,
                        "unclear_since": {"$ifNull": ["$unclear_since", now]},
                    }
                }
            ],
            sort=[("rank", 1), ("next_at", 1), ("_id", 1)],
        )
        return {**before, "tries": before["tries"] + 1} if before else None

    async def try_again(
        self, message: Record, at: datetime, *, unclear: bool, counted: bool = True
    ) -> None:
        """`unclear`: it could have been sent. `counted`: whether this was a try at all."""
        fields: Record = {"next_at": at, "tries": message["tries"] - (not counted)}
        change: Record = {"$set": fields}
        if "unclear_since" not in message and not unclear:
            change["$unset"] = {"unclear_since": 1}
        await self._database["messages"].update_one(
            {"_id": message["_id"], "state": "waiting"}, change
        )

    async def give_up(self, before: datetime, news: datetime, now: datetime) -> Record | None:
        """Ends one message that has waited since `before`, or a newsletter since `news`. None if
        there is none."""
        old = [
            {"kind": {"$ne": "news"}, "created_at": {"$lte": before}},
            {"kind": "news", "created_at": {"$lte": news}},
        ]
        found = await self._database["messages"].find_one(
            {"state": "waiting", "next_at": {"$lte": now}, "$or": old}
        )
        if found:
            state = "unknown" if "unclear_since" in found else "failed"
            await self.message_done(found["_id"], state)
            return {**found, "state": state}
        return None

    async def order_of(self, message: Record, now: datetime, most: int) -> Record | None:
        """What a message about an order needs, or None if nobody should get it any more."""
        found = {"_id": message["order_id"], "store_id": message["on_store"]}
        order = await self._database["orders"].find_one(found)
        store = await self._database["stores"].find_one({"_id": message["on_store"]})
        if order is None or store is None or not order.get("customer_email"):
            return None
        if order["details_until"] is None or order["details_until"] <= now:
            return None
        # Nobody can fill the mailbox of somebody else with orders.
        about = f"order messages\n{order['customer_email']}\n{now:%Y%m%d}"
        key = hashlib.sha256(about.encode()).digest()
        counted = AccountData(self._database).count_attempt(key, now + timedelta(days=1))
        if message["tries"] == 1 and await counted > most:
            return None
        brand = await self._database["brand_profiles"].find_one(
            {"store_id": store["_id"], "status": "approved"}
        )
        here = {"store_id": store["_id"]}
        logo = await self._database["store_images"].find_one(
            {**here, "kind": "logo", "current": True, "status": "kept"}, {"tone": 1}
        )
        receipts = self._database["receipts"].find({**here, "order_id": order["_id"]})
        return {
            "order": order,
            "name": brand["name"] if brand else store["public_name"],
            "public_name": store["public_name"],
            "colors": brand["colors"] if brand else {},
            "logo_tone": logo.get("tone", "mixed") if logo else None,
            "receipts": await receipts.sort("number", 1).to_list(),
            "contact": (store.get("contact") or {}).get("email", ""),
        }

    async def person_of(
        self, message: Record, what: Literal["orders", "stock", "week"]
    ) -> Record | None:
        """Whom an email about a store is for, or None if this person gets it no more."""
        store_id, user_id = message["on_store"], message["user_id"]
        choices = MailChoiceData(self._database)
        if user_id not in await choices.people(store_id, None, what):
            return None
        user = await self.user({"_id": user_id})
        store = await self._database["stores"].find_one({"_id": store_id})
        if user is None or store is None:
            return None
        brand = await self._database["brand_profiles"].find_one(
            {"store_id": store_id, "status": "approved"}
        )
        return {
            "email": user["email"],
            "language": user.get("language", "en"),
            "name": brand["name"] if brand else store.get("public_name", ""),
            "workspace_id": store["workspace_id"],
            "stop_key": (await choices.of(store_id, user_id))["stop_key"],
            "store": StoreData(self._database, store_id),
            "stock_told": store.get("stock_told", []),
        }

    async def told_stock(self, store_id: UUID, told: list[Record]) -> None:
        await self._database["stores"].update_one({"_id": store_id}, {"$set": {"stock_told": told}})

    async def orders_for(self, message: Record) -> Record | None:
        """What an email about new orders needs, or None if this person gets it no more."""
        store_id = message["on_store"]
        person = await self.person_of(message, "orders")
        if person is None:
            return None
        about: Record = {"store_id": store_id, "is_test": False}
        if message["kind"] == "new_order":
            about["_id"] = message["order_id"]
        else:
            begin = datetime.strptime(message["once"].rpartition("/")[2], "%Y%m%d%H")
            begin = begin.replace(tzinfo=UTC)
            about["created_at"] = {"$gte": begin, "$lt": begin + timedelta(hours=1)}
        orders = await self._database["orders"].find(about).sort("number", 1).to_list()
        return {
            **person,
            # The first ones of a busy hour had an email each.
            "orders": orders if message["kind"] == "new_order" else orders[ALONE:],
        }

    @property
    def news(self) -> "NewsData":
        return NewsData(self._database)

    @property
    def silent(self) -> "SilentData":
        return SilentData(self._database)

    async def message_done(self, message_id: UUID, state: str, to: str = "") -> None:
        """Whom it was for is not kept, except as a fingerprint (013, FR-1241)."""
        fields: Record = {"state": state, "over_at": datetime.now(UTC) + MESSAGE_KNOWN}
        if to:
            fields["to_print"] = SilentData.print_of(to)
        await self._database["messages"].update_one(
            {"_id": message_id}, {"$set": fields, "$unset": {"email": 1}}
        )

    async def drop_message(self, message_id: UUID) -> None:
        await self._database["messages"].delete_one({"_id": message_id})

    async def note(
        self,
        action: str,
        account_id: UUID | None = None,
        *,
        on_store: UUID | None = None,
        reason: str = "",
    ) -> None:
        """Adds to the record of what the operator did. Nothing can change or remove it."""
        entry: Record = {"_id": uuid4(), "at": datetime.now(UTC), "action": action}
        more = {"account_id": account_id, "on_store": on_store, "reason": reason[:500]}
        entry |= {name: value for name, value in more.items() if value}
        await self._database["operator_log"].insert_one(entry)

    async def accesses(self, account_id: UUID) -> list[Record]:
        """When the operator opened something private of this person, and why."""
        query = {"account_id": account_id, "action": "private_opened"}
        found = self._database["operator_log"].find(query).sort("at", -1).limit(100)
        entries = []
        for one in await found.to_list():
            store = await self._database["stores"].find_one({"_id": one["on_store"]})
            space = store and await self._database["workspaces"].find_one(
                {"_id": store["workspace_id"]}
            )
            name = space["name"] if space else ""
            entries.append({"at": one["at"], "reason": one["reason"], "store": name})
        return entries


def _usable(token_hash: bytes, now: datetime) -> Record:
    return {"token_hash": token_hash, "expires_at": {"$gt": now}, "used_at": {"$exists": False}}


class NewsData:
    """What newsletters need beyond one store: sending, reports, and complaints (013, story 7)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def for_reader(self, message: Record) -> Record | None:
        """The reader, the newsletter, and what readers know of the store."""
        store = await self._database["stores"].find_one({"_id": message["on_store"]})
        here = {"store_id": message["on_store"]}
        reader = await self._database["readers"].find_one({**here, "_id": message["reader_id"]})
        if store is None or reader is None or not store.get("public_access"):
            return None
        if store.get("closed_for"):
            return None
        news = None
        if "news_id" in message:
            news = await self._database["newsletters"].find_one({**here, "_id": message["news_id"]})
        brand = await self._database["brand_profiles"].find_one({**here, "status": "approved"})
        logo = await self._database["store_images"].find_one(
            {**here, "kind": "logo", "current": True, "status": "kept"}, {"tone": 1}
        )
        return {
            "store": store,
            "reader": reader,
            "news": news,
            "name": brand["name"] if brand else store["public_name"],
            "public_name": store["public_name"],
            "colors": brand["colors"] if brand else {},
            "logo_tone": logo.get("tone", "mixed") if logo else None,
        }

    async def send(self, store_id: UUID, news_id: UUID, readers: list[UUID]) -> None:
        """Puts one message for each reader into the queue, or none. Raises ConditionFailed if it
        is no draft any more."""
        now = datetime.now(UTC)
        change = {"state": "sending", "to": len(readers), "sent_at": now, "updated_at": now}
        about = {"kind": "news", "on_store": store_id, "news_id": news_id, **_waits("news", now)}

        async def work(session: AsyncClientSession) -> None:
            draft = {"_id": news_id, "store_id": store_id, "state": "draft"}
            changed = await self._database["newsletters"].update_one(
                draft, {"$set": change}, session=session
            )
            if changed.matched_count == 0:
                raise ConditionFailed("newsletters")
            await self._database["messages"].insert_many(
                [{"_id": uuid4(), "reader_id": one, **about} for one in readers], session=session
            )

        await _together(self._database, work)

    async def waiting(self, news: list[UUID]) -> dict[UUID, int]:
        steps: list[Record] = [
            {"$match": {"news_id": {"$in": news}, "state": "waiting"}},
            {"$group": {"_id": "$news_id", "n": {"$sum": 1}}},
        ]
        found = await (await self._database["messages"].aggregate(steps)).to_list()
        return {one["_id"]: one["n"] for one in found}

    async def drop_waiting(self, news_id: UUID) -> None:
        await self._database["messages"].delete_many({"news_id": news_id, "state": "waiting"})

    async def end(self, reader_id: UUID) -> None:
        await self._database["readers"].delete_one({"_id": reader_id})

    async def left(self, number: UUID, email: str) -> bool:
        """The button for leaving that mailboxes show themselves. Only with the right address."""
        message = await self._database["messages"].find_one(
            {"_id": number, "to_print": SilentData.print_of(email), "reader_id": {"$exists": True}}
        )
        if message:
            await self.end(message["reader_id"])
        return message is not None

    async def by_key(self, store_id: UUID, key: str) -> Record | None:
        return await self._database["readers"].find_one({"store_id": store_id, "stop_key": key})

    async def confirm(self, reader_id: UUID, now: datetime) -> bool:
        changed = await self._database["readers"].update_one(
            {"_id": reader_id, "state": "asked"},
            {"$set": {"state": "reads", "agreed_at": now}, "$unset": {"over_at": 1}},
        )
        return changed.modified_count == 1

    async def too_many_complaints(self, store_id: UUID, now: datetime) -> bool:
        """At least 3, and more than 1 in 1,000, in 30 days. Then this store sends no more."""
        lately = {"store_id": store_id, "sent_at": {"$gt": now - timedelta(days=30)}}
        found = await self._database["newsletters"].find(lately).to_list()
        spam, to = (sum(one.get(name, 0) for one in found) for name in ("spam", "to"))
        if spam < 3 or spam * 1000 <= to:
            return False
        await self.set_state(store_id, "stopped")
        return True

    async def set_state(self, store_id: UUID, state: Literal["allowed", "stopped"]) -> bool:
        changed = await self._database["stores"].update_one(
            {"_id": store_id}, {"$set": {"news": state}}
        )
        return changed.matched_count == 1

    async def stores(self) -> list[Record]:
        """For the operator: which stores may, and which were stopped."""
        query = {"news": {"$exists": True}}
        found = await self._database["stores"].find(query, {"public_name": 1, "news": 1}).to_list()
        return [{"address": one.get("public_name", "?"), "state": one["news"]} for one in found]


class SilentData:
    """Addresses that do not work. Only a fingerprint is kept (013, FR-1223, R7)."""

    LASTS = timedelta(days=180)  # then it is tried again

    def __init__(self, database: Database) -> None:
        self._database = database

    @staticmethod
    def print_of(email: str) -> bytes:
        return hashlib.sha256(f"silent address\n{email.strip().lower()}".encode()).digest()

    async def about(self, email: str) -> Record | None:
        """Why and since when nothing is sent there. None: it works, as far as we know."""
        query = {
            "_id": self.print_of(email),
            "over_at": {"$gt": datetime.now(UTC)},
            "asked_again": {"$exists": False},
        }
        return await self._database["silent_addresses"].find_one(query)

    async def mark(
        self, email: str, reason: Literal["no_mailbox", "blocked", "refused"], now: datetime
    ) -> None:
        fields = {"reason": reason, "since": now, "over_at": now + self.LASTS}
        await self._database["silent_addresses"].update_one(
            {"_id": self.print_of(email)},
            {"$set": fields, "$unset": {"asked_again": 1}},
            upsert=True,
        )

    async def works_again(self, email: str, account_id: UUID, now: datetime) -> bool:
        """The person says so. If it does not, the next report marks it again."""
        changed = await self._database["silent_addresses"].update_one(
            {"_id": self.print_of(email)}, {"$set": {"asked_again": now, "account_id": account_id}}
        )
        return changed.matched_count == 1

    async def still_blocked(self) -> list[Record]:
        """Accounts whose address works, as they say, and that the service still blocks."""
        query = {
            "reason": "blocked",
            "account_id": {"$exists": True},
            "asked_again": {"$exists": False},
        }
        found = await self._database["silent_addresses"].find(query).limit(100).to_list()
        ids = [one["account_id"] for one in found]
        people = self._database["users"].find({"_id": {"$in": ids}}, {"email": 1})
        prints = {one["_id"] for one in found}
        return [
            {"account_id": one["_id"], "email": one["email"]}
            for one in await people.to_list()
            if self.print_of(one["email"]) in prints
        ]


class MailChoiceData:
    """Who gets emails about a store (013, FR-1225)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def people(
        self,
        store_id: UUID,
        session: AsyncClientSession | None = None,
        what: Literal["orders", "stock", "week"] = "orders",
    ) -> list[UUID]:
        """The owner, and helpers who can open what it is about, without who does not want it."""
        store = await self._database["stores"].find_one({"_id": store_id}, session=session)
        space = store and await self._database["workspaces"].find_one(
            {"_id": store["workspace_id"]}, session=session
        )
        if not space:
            return []
        part = "products" if what == "stock" else "orders"
        query = {"store_id": store_id, "state": "works", part: True}
        helpers = await self._database["helpers"].find(query, session=session).to_list()
        chosen = await (
            self._database["mail_choices"].find({"store_id": store_id}, session=session).to_list()
        )
        by_person = {one["user_id"]: one for one in chosen}
        everybody = [space["owner_id"], *(one["user_id"] for one in helpers if "user_id" in one)]
        return [one for one in everybody if wants(by_person.get(one), what)]

    async def of(self, store_id: UUID, user_id: UUID) -> Record:
        """What this person has chosen. Made at the first look, with what holds for everybody."""
        who = {"store_id": store_id, "user_id": user_id}
        new: Record = {"_id": uuid4(), "stop_key": secrets.token_hex(16)}
        new |= {str(name): wanted for name, wanted in AT_FIRST.items()}
        found = await self._database["mail_choices"].find_one_and_update(
            who, {"$setOnInsert": new}, upsert=True, return_document=ReturnDocument.AFTER
        )
        assert found  # noqa: S101 (it was just made)
        return dict(found)

    async def choose(self, store_id: UUID, user_id: UUID, wanted: Mapping[str, bool]) -> None:
        await self.of(store_id, user_id)
        await self._database["mail_choices"].update_one(
            {"store_id": store_id, "user_id": user_id}, {"$set": dict(wanted)}
        )

    async def stop(self, key: str, what: Literal["orders", "stock", "week"]) -> bool:
        """With the key from an email. It can only switch off. False for an unknown one."""
        changed = await self._database["mail_choices"].update_one(
            {"stop_key": key}, {"$set": {what: False}}
        )
        return changed.matched_count == 1

    async def ask_for_the_week(self, now: datetime) -> int:
        """One message for each person who wants it. Safe to repeat on the same day."""
        asked = 0
        wanted = await self._database["mail_choices"].find({"week": True}).to_list()
        for one in wanted:
            store = await self._database["stores"].find_one(
                {"_id": one["store_id"], "public_access": True}, {"_id": 1}
            )
            if not store or one["user_id"] not in await self.people(one["store_id"], None, "week"):
                continue
            about = {"kind": "week", "on_store": one["store_id"], "user_id": one["user_id"]}
            changed = await self._database["messages"].update_one(
                {"once": f"week/{one['store_id']}/{one['user_id']}/{now:%Y%m%d}"},
                {"$setOnInsert": {"_id": uuid4(), **about, **_waits("week", now)}},
                upsert=True,
            )
            asked += changed.upserted_id is not None
        return asked


class MailData:
    """How sending goes. Only numbers: no address, no person, and no store (013, FR-1221)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def state(self) -> Record:
        """What the service said last."""
        return await self._database["server"].find_one({"_id": "mail"}) or {}

    async def _say(self, change: Record) -> None:
        change = {**change, "$setOnInsert": {"count": 0}}
        await self._database["server"].update_one({"_id": "mail"}, change, upsert=True)

    async def heard(self, left: Iterable[tuple[str, int, int, datetime]]) -> None:
        """What is left of an hour, a day, or a month, as the service counts it."""
        fields: Record = {}
        for span, limit, rest, until in left:
            fields |= {f"{span}_limit": limit, f"{span}_left": rest, f"{span}_until": until}
        if fields:
            await self._say({"$set": fields})

    async def pause(self, until: datetime, now: datetime, *, wrong: bool) -> None:
        fields = {"wait_until": until}
        if wrong and "wrong_since" not in await self.state():
            fields["wrong_since"] = now
        await self._say({"$set": fields})

    async def works(self) -> None:
        await self._say({"$unset": {"wait_until": 1, "wrong_since": 1}})

    async def used(self, now: datetime) -> tuple[int, int]:
        """How many went out on this day, and in this month. In UTC, as the service counts."""
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        went = {"$add": [{"$ifNull": ["$sent", 0]}, {"$ifNull": ["$unknown", 0]}]}
        steps: list[Record] = [
            {"$match": {"day": {"$gte": today.replace(day=1)}}},
            {"$group": {"_id": "$day", "went": {"$sum": went}}},
        ]
        days = await (await self._database["mail_days"].aggregate(steps)).to_list()
        found = {one["_id"]: int(one["went"]) for one in days}
        return found.get(today, 0), sum(found.values())

    async def count(self, kind: str, what: str, now: datetime) -> None:
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        new = {"day": day, "kind": kind, "over_at": day + timedelta(days=40)}
        await self._database["mail_days"].update_one(
            {"_id": f"{day:%Y-%m-%d}/{kind}"},
            {"$inc": {what: 1}, "$setOnInsert": new},
            upsert=True,
        )

    async def reported(
        self, number: UUID, what: Literal["delivery", "bounce", "spam"], email: str, now: datetime
    ) -> Record | None:
        """Each report about a message counts once, and only with the address that it went to."""
        message = await self._database["messages"].find_one_and_update(
            {
                "_id": number,
                "state": {"$in": ["sent", "unknown"]},
                "to_print": SilentData.print_of(email),
                "reports": {"$ne": what},
            },
            {"$push": {"reports": what}},
        )
        if message:
            names = {"delivery": "arrived", "bounce": "bounced", "spam": "spam"}
            await self.count(message["kind"], names[what], now)
            if "news_id" in message and what != "bounce":
                await self._database["newsletters"].update_one(
                    {"_id": message["news_id"]}, {"$inc": {names[what]: 1}}
                )
        return message

    async def warn(self, day: datetime | None, month: datetime | None) -> bool:
        """True only once for each day, and once for each month."""
        fresh: Record = {}
        if day:
            fresh["warned_day"] = day
        if month:
            fresh["warned_month"] = month
        state = await self.state()
        new = {name: value for name, value in fresh.items() if state.get(name) != value}
        if new:
            await self._say({"$set": new})
        return bool(new)

    async def numbers(self, now: datetime) -> list[Record]:
        """Of the last 30 days, for each kind of message."""
        since = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=29)
        names = ("sent", "arrived", "bounced", "spam", "failed", "unknown")
        sums = {name: {"$sum": {"$ifNull": [f"${name}", 0]}} for name in names}
        steps: list[Record] = [
            {"$match": {"day": {"$gte": since}}},
            {"$group": {"_id": "$kind", **sums}},
            {"$sort": {"sent": -1, "_id": 1}},
        ]
        found = await (await self._database["mail_days"].aggregate(steps)).to_list()
        return [{"kind": one.pop("_id"), **one} for one in found]

    async def waiting(self) -> int:
        return await self._database["messages"].count_documents({"state": "waiting"})

    async def many_bounce(self, now: datetime) -> bool:
        """More than 5 percent of at least 20 on this day."""
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        days = await self._database["mail_days"].find({"day": today}).to_list()
        sent = sum(one.get("sent", 0) for one in days)
        return sent >= 20 and sum(one.get("bounced", 0) for one in days) * 20 > sent


class SignUpData:
    """Whether everybody may make an account, and the accounts that wait for their first link."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def state(self) -> Record:
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        return {
            "sign_up": found.get("sign_up", "closed"),
            "closed_itself": "flooded_at" in found,
        }

    async def switch(self, to: Literal["closed", "open"]) -> None:
        change = {
            "$set": {"sign_up": to, "updated_at": datetime.now(UTC)},
            "$unset": {"flooded_at": 1},
        }
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)

    async def close_itself(self) -> bool:
        """False if somebody else has closed it already."""
        now = datetime.now(UTC)
        changed = await self._database["settings"].update_one(
            {"_id": "owners", "sign_up": "open"},
            {"$set": {"sign_up": "closed", "updated_at": now, "flooded_at": now}},
        )
        return changed.modified_count == 1

    async def recent(self, since: datetime) -> int:
        """Every sign-up asks for one of these messages, also with a known address."""
        query = {"kind": {"$in": ["join", "known"]}, "created_at": {"$gte": since}}
        return await self._database["messages"].count_documents(query)

    async def add(self, user: Record) -> UUID | None:
        """The account that now waits, or None if somebody uses this address.

        Whoever signs up again before confirming replaces the password."""
        users = self._database["users"]
        again = {name: value for name, value in user.items() if name not in ("_id", "email")}
        waiting = {"email": user["email"], "waiting": True}
        found = await users.find_one_and_update(waiting, {"$set": again})
        if found:
            return cast("UUID", found["_id"])
        try:
            await users.insert_one({**user, "waiting": True})
        except DuplicateKeyError:
            return None
        return cast("UUID", user["_id"])


class UsageData:
    """What owners used in each month, and their own limits."""

    COUNTED = ("ai", "searches", "pictures")
    FREE_FAILURES = 10  # a month. Later ones count, so that nobody can repeat them without end.

    def __init__(self, database: Database) -> None:
        self._database = database

    async def prices(self, now: datetime) -> dict[str, int] | None:
        return await CreditData(self._database).prices(now)

    async def has_plan(self, account_id: UUID, now: datetime) -> bool:
        return await CreditData(self._database).runs(account_id, now)

    async def limits_of(self, account_id: UUID) -> dict[str, int]:
        """The numbers for everybody, then of the plan, and then those for this person."""
        everybody = await self._database["settings"].find_one({"_id": "owners"}) or {}
        fields = {"limits": 1, "plan": 1}
        user = await self._database["users"].find_one({"_id": account_id}, fields) or {}
        plan = user.get("plan")
        if plan and plan["stopped"]:
            return dict.fromkeys(plan["limits"], 0)
        paid = dict(plan["limits"]) if plan else {}
        if plan and (before := plan.get("before")) and before["until"] > datetime.now(UTC):
            # A smaller plan takes nothing away that was paid for.
            paid = {name: max(paid[name], before["limits"][name]) for name in paid}
        return {**everybody.get("limits", {}), **paid, **user.get("limits", {})}

    async def begin(self, account_id: UUID, month: str) -> None:
        """Makes sure that there is a record to change."""
        zero = {"_id": uuid4(), **dict.fromkeys(self.COUNTED, 0), "turn": 0}
        try:
            await self._database["usage"].update_one(
                {"account_id": account_id, "month": month}, {"$setOnInsert": zero}, upsert=True
            )
        except DuplicateKeyError:
            pass  # another request was faster

    async def take(self, part: Take, store_id: UUID, session: AsyncClientSession) -> None:
        """Everybody who takes changes the same record, so two requests cannot pass a limit."""
        whose = {"account_id": part.account_id, "month": part.month}
        fits = {
            name: {"$lte": part.limits[name] - amount}
            for name, amount in part.amounts.items()
            if amount
        }
        changed = await self._database["usage"].update_one(
            {**whose, **fits}, {"$inc": {**part.amounts, "turn": 1}}, session=session
        )
        if changed.matched_count == 0:
            found = await self._database["usage"].find_one(whose, session=session) or {}
            for name, amount in part.amounts.items():
                if amount and found.get(name, 0) + amount > part.limits[name]:
                    raise LimitReached(name, part.limits[name])
            raise ConditionFailed("usage")
        if part.publishes:
            await self.check_online(part.account_id, part.limits["online"], store_id, session)

    async def check_online(
        self, account_id: UUID, limit: int, store_id: UUID, session: AsyncClientSession
    ) -> None:
        """Counts the owner's other stores that are online, or on their way there."""
        await self._database["server"].update_one(
            {"_id": "places"}, {"$inc": {"count": 1}}, upsert=True, session=session
        )
        spaces = self._database["workspaces"].find({"owner_id": account_id}, session=session)
        ids = [one["_id"] for one in await spaces.to_list()]
        stores = await (
            self._database["stores"]
            .find({"workspace_id": {"$in": ids}, "_id": {"$ne": store_id}}, session=session)
            .to_list()
        )
        online = {
            one["_id"] for one in stores if one["public_access"] and not one.get("closed_for")
        }
        coming = self._database["jobs"].find(
            {
                "store_id": {"$in": [one["_id"] for one in stores]},
                "kind": "publish_store",
                "status": {"$in": ["queued", "running"]},
            },
            session=session,
        )
        online |= {one["store_id"] for one in await coming.to_list()}
        if len(online) >= limit:
            raise LimitReached("online", limit)

    async def read(self, account_id: UUID, month: str) -> dict[str, int]:
        whose = {"account_id": account_id, "month": month}
        found: Record = await self._database["usage"].find_one(whose) or {}
        spaces = await self._database["workspaces"].find({"owner_id": account_id}).to_list()
        query = {"workspace_id": {"$in": [one["_id"] for one in spaces]}, "public_access": True}
        online = await self._database["stores"].count_documents({**query, **_NOT_CLOSED})
        counted = {name: int(found.get(name, 0)) for name in self.COUNTED}
        return {**counted, "stores": len(spaces), "online": online}

    async def settle(self, job: Record) -> None:
        """Only what was really used counts.

        A failure of an outside service or of Store Builder costs nothing. One that comes from what
        was asked for is free as well, until there were too many in this month (GAP-018).
        """
        taken, used = job["reserved"], job.get("usage", {})
        counts = {
            "ai": min(taken["ai"], 1 if used.get("calls") else 0),
            "searches": min(taken["searches"], used.get("searches", 0)),
            "pictures": min(taken["pictures"], used.get("images", 0)),
        }
        about = job.get("input", {})
        agreed = about.get("pictures")  # only of a new store (009, FR-814)
        if agreed is not None:  # what was saved counts here, and not each try
            counts["pictures"] = min(
                taken["pictures"],
                await self._database["store_images"].count_documents(
                    {"store_id": job["store_id"], "job_id": job["_id"]}
                ),
            )
        not_made = (agreed - counts["pictures"]) * about["each"] if agreed else 0
        if "photos" in about:  # suggestions that did not arrive (012, FR-1121)
            not_made = (fives(about["photos"]) - fives(used.get("photos", 0))) * about["each"]
        failed = job["status"] == "failed"
        # Only work that was really done, and then failed because of the request.
        own = failed and any(counts.values()) and job.get("error_code") in OWN_FAILURES

        async def work(session: AsyncClientSession) -> None:
            changed = await self._database["jobs"].update_one(
                {"_id": job["_id"], "settled": False, "status": {"$in": _OVER}},
                {"$set": {"settled": True}},
                session=session,
            )
            if changed.modified_count:
                whose = {"account_id": taken["account_id"], "month": taken["month"]}
                usage = self._database["usage"]
                before = await usage.find_one(whose, session=session) or {}
                free = failed and not (own and before.get("failures", 0) >= self.FREE_FAILURES)
                # Cancelled work costs its price only if something was made already.
                nothing = job["status"] == "cancelled" and not any(
                    used.get(name) for name in ("calls", "searches", "images")
                )
                if taken.get("purses") and (free or nothing):
                    await CreditData(self._database).give_back(job, session)
                elif taken.get("purses") and not_made:
                    await CreditData(self._database).give_back(job, session, not_made)
                change = {
                    name: (0 if free else counts[name]) - taken[name] for name in self.COUNTED
                }
                if own:
                    change["failures"] = 1
                await usage.update_one(whose, {"$inc": change}, session=session)

        if job["status"] in _OVER:
            await _together(self._database, work)


_OVER = ["succeeded", "failed", "cancelled"]
# Failures that somebody can cause again and again with the same request. All other codes, such as a
# service that is off, never count (FR-330 of specs/004). See FAILURES in jobs/queue.py.
OWN_FAILURES = frozenset(
    {
        "change_failed",
        "checks_failed",
        "image_refused",
        "image_unusable",
        "model_output_invalid",
        "model_refused",
        "usage_limit",
    }
)


class CostData:
    """What AI work costs the operator (008, FR-713). It knows no account and no store."""

    LOOK_BACK = timedelta(days=7)

    def __init__(self, database: Database) -> None:
        self._database = database

    async def write(self, job: Record | None) -> None:
        """One entry for each finished job, with the prices of now. Safe to repeat."""
        if job is None or job["status"] not in _OVER:
            return
        prices = await CreditData(self._database).price_list(datetime.now(UTC))
        entry = entry_of(job, job.get("finished_at") or datetime.now(UTC), prices)
        if "credits" in job.get("reserved", {}):  # what was really charged
            entry["credits"] = job["reserved"]["credits"] if job["reserved"]["purses"] else 0
        if provider := await self.provider(datetime.now(UTC)):
            entry["cost"] = cost_of(entry, provider)
        try:
            await self._database["job_costs"].insert_one(entry)
        except DuplicateKeyError:
            pass  # written before, and never changed by a later price

    async def write_missing(self, now: datetime) -> int:
        """For jobs whose program stopped just before writing it down."""
        query = {"finished_at": {"$gte": now - self.LOOK_BACK}, "status": {"$in": _OVER}}
        found = await self._database["jobs"].aggregate(
            [
                {"$match": query},
                {
                    "$lookup": {
                        "from": "job_costs",
                        "localField": "_id",
                        "foreignField": "_id",
                        "as": "cost",
                    }
                },
                {"$match": {"cost": []}},
                {"$limit": 500},
            ]
        )
        jobs = await found.to_list()
        for job in jobs:
            await self.write(job)
        return len(jobs)

    async def provider(self, now: datetime) -> Record | None:
        """What the providers charge now. None until the operator has said it."""
        return await self._database["provider_costs"].find_one(
            {"begins": {"$lte": now}}, sort=[("begins", -1), ("_id", -1)]
        )

    async def set_provider(self, charged: Record, now: datetime) -> None:
        """Counts from now. Work from before that has no cost yet gets one, and all other stays."""
        await self._database["provider_costs"].insert_one(
            {"_id": uuid4(), "begins": now, **charged}
        )
        waiting = self._database["job_costs"].find({"cost": {"$exists": False}})
        async for entry in waiting:
            await self._database["job_costs"].update_one(
                {"_id": entry["_id"], "cost": {"$exists": False}},
                {"$set": {"cost": cost_of(entry, charged)}},
            )

    async def month(self, month: str) -> list[Record]:
        """For each kind and each end: how many, and what they used, cost, and bring in."""
        used = ("credits", "input", "output", "searches", "pictures", "cost")
        found = await self._database["job_costs"].aggregate(
            [
                {"$match": {"month": month}},
                {
                    "$group": {
                        "_id": {
                            "kind": "$kind",
                            "ended": "$ended",
                            "paid": {"$gt": ["$credits", 0]},
                        },
                        "count": {"$sum": 1},
                        "highest": {"$max": "$cost"},
                        "most_text": {"$max": {"$add": ["$input", "$output"]}},
                        "without_cost": {"$sum": {"$cond": [{"$gte": ["$cost", 0]}, 0, 1]}},
                        **{name: {"$sum": f"${name}"} for name in used},
                    }
                },
            ]
        )
        return await found.to_list()

    async def agents(self, month: str) -> list[Record]:
        """What each AI agent used in one month, in all kinds of work together."""
        used = ("answers", "again", "input", "output", "tenths")
        found = await self._database["job_costs"].aggregate(
            [
                {"$match": {"month": month}},
                {"$unwind": "$agents"},
                {
                    "$group": {
                        "_id": "$agents.agent",
                        **{name: {"$sum": f"$agents.{name}"} for name in used},
                    }
                },
            ]
        )
        return await found.to_list()

    async def money(self, begins: datetime, ends: datetime) -> dict[str, int]:
        """What owners paid for plans and credits, in cents of each currency."""
        paid: dict[str, int] = {}
        for name in ("plan_payments", "credit_payments"):
            found = await self._database[name].aggregate(
                [
                    {
                        "$match": {
                            "state": "confirmed",
                            "decided_at": {"$gte": begins, "$lt": ends},
                        }
                    },
                    {"$group": {"_id": "$currency", "sum": {"$sum": "$price_minor"}}},
                ]
            )
            for one in await found.to_list():
                paid[one["_id"]] = paid.get(one["_id"], 0) + one["sum"]
        return paid


class CreditData:
    """The credits of owners (008). Nothing else writes to `credits` or `credit_changes`.

    An entry of the list is never changed. The key of an entry makes everything safe to repeat, and
    everybody changes the same record of an account, so nobody can spend the same credits twice.
    """

    def __init__(self, database: Database) -> None:
        self._database = database

    async def change[T](
        self,
        account_id: UUID,
        now: datetime,
        key: str = "",
        act: Callable[[Ledger], T] | None = None,
        session: AsyncClientSession | None = None,
    ) -> T | None:
        """Does `act`, unless there is an entry with this key already. Then it returns None.

        What has begun or ended until now is always written down first. With a session, it belongs
        to the transaction of whoever calls.
        """

        async def work(session: AsyncClientSession) -> T | None:
            book = await self._open(account_id, now, session)
            done = None
            changes = self._database["credit_changes"]
            if act and await changes.find_one({"key": key}, {"_id": 1}, session=session) is None:
                done = act(book)
            if book.entries or book.empty_ended:
                await self._save_changes(book, session)
                await self._save_purses(book, session)
            return done

        if session is not None:
            return await work(session)
        return await _together(self._database, work)

    async def _open(self, account_id: UUID, now: datetime, session: AsyncClientSession) -> Ledger:
        found = await self._database["credits"].find_one({"_id": account_id}, session=session)
        kept = found or {"purses": [], "turn": 0}
        book = Ledger(account_id, now, kept["purses"], kept["turn"])
        book.end_over()
        months = self._database["credit_months"]
        due = {"account_id": account_id, "opened": False, "begins": {"$lte": now}}
        for month in await months.find(due, session=session).sort("begins", 1).to_list():
            book.add("month", month["amount"], month["ends"], f"month:{month['_id']}")
            await months.update_one(
                {"_id": month["_id"]}, {"$set": {"opened": True}}, session=session
            )
            book.end_over()  # if nobody has looked for more than a month
        return book

    async def _save_changes(self, book: Ledger, session: AsyncClientSession) -> None:
        if book.entries:
            await self._database["credit_changes"].insert_many(book.entries, session=session)

    async def _save_purses(self, book: Ledger, session: AsyncClientSession) -> None:
        await self._database["credits"].update_one(
            {"_id": book.account_id},
            {"$set": {"purses": book.purses, "turn": book.turn}},
            upsert=True,
            session=session,
        )

    async def read(self, account_id: UUID, now: datetime) -> Ledger:
        """What is left now. Writes only if something has begun or ended."""
        if await self._is_due(account_id, now):
            await self.change(account_id, now)
        found = await self._database["credits"].find_one({"_id": account_id})
        return (
            Ledger(account_id, now, found["purses"], found["turn"])
            if found
            else Ledger(account_id, now)
        )

    async def prices(self, now: datetime) -> dict[str, int] | None:
        """What each kind of work costs now. None before the day that the operator has chosen."""
        begins = await self.begins()
        return None if begins is None or begins > now else await self.price_list(now)

    async def begins(self) -> datetime | None:
        """The day on which credits begin, if the operator has chosen one."""
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        day: datetime | None = found.get("credits_from")
        return day

    @property
    def database(self) -> Database:
        return self._database

    async def choose_day(self, day: datetime | None, now: datetime) -> bool:
        """Sets, moves, or stops the day. False if it has begun: then there is no way back."""
        begins = await self.begins()
        if begins is not None and begins <= now:
            return False
        set_: Record = {"updated_at": now, **({"credits_from": day} if day else {})}
        change: Record = {"$set": set_, **({} if day else {"$unset": {"credits_from": 1}})}
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)
        return True

    async def owners_since(self, before: datetime, operator: str) -> list[Record]:
        """Everybody with a store of their own that was made before this moment. Helpers are not in
        it, and nobody who only has an account, because they have nothing to lose."""
        made = {"created_at": {"$lt": before}}
        ids = await self._database["workspaces"].distinct("owner_id", made)
        query = {"_id": {"$in": ids}, "email": {"$ne": operator}, "waiting": {"$ne": True}}
        found = self._database["users"].find(query, {"email": 1, "plan": 1})
        return await found.to_list()

    async def without_plan(self, now: datetime, operator: str) -> int:
        return sum("plan" not in one for one in await self.owners_since(now, operator))

    async def tell_day(self, account_id: UUID, day: datetime, left: int) -> bool:
        """True only once for each message about this day."""
        told = {"credits_told.day": day, "credits_told.left": {"$lte": left}}
        changed = await self._database["users"].update_one(
            {"_id": account_id, "$nor": [told]},
            {"$set": {"credits_told": {"day": day, "left": left}}},
        )
        return changed.modified_count == 1

    async def begin_before(self, account_id: UUID, day: datetime, normal: dict[str, int]) -> bool:
        """The plan of owners who never had one. It has just ended, so the 14 days begin."""
        everybody = await self._database["settings"].find_one({"_id": "owners"}) or {}
        plan = {
            "name": "Before",
            "limits": {**normal, **everybody.get("limits", {})},
            "since": day,
            "paid_until": day,
            "warned": [14, 7, 1],
            "stopped": False,
        }
        new = {"_id": account_id, "plan": {"$exists": False}}
        changed = await self._database["users"].update_one(new, {"$set": {"plan": plan}})
        return changed.modified_count == 1

    async def credit_old_plan(self, account_id: UUID, day: datetime, now: datetime) -> bool:
        """Somebody paid for a plan before plans had credits.

        For the rest of the paid time it brings those that the same plan has now, or else those of
        the cheapest plan that is offered.
        """
        newest = await self._database["plan_payments"].find_one(
            {"account_id": account_id, "state": "confirmed"}, sort=[("decided_at", -1)]
        )
        offered = self._database["plans"].find({"state": "offered", "credits": {"$gte": 1}})
        plans = await offered.sort([("price_minor", 1), ("_id", 1)]).to_list()
        same = [one for one in plans if newest and one["_id"] == newest["plan_id"]]
        if not plans:
            return False
        credits = (same or plans)[0]["credits"]

        async def work(session: AsyncClientSession) -> bool:
            old = {"_id": account_id, "plan.credits": {"$exists": False}}
            user = await self._database["users"].find_one_and_update(
                {**old, "plan.paid_until": {"$gt": now}},
                {"$set": {"plan.credits": credits}},
                session=session,
            )
            if user is None:
                return False
            months = rest_of(account_id, credits, day, user["plan"]["paid_until"])
            await self._database["credit_months"].insert_many(months, session=session)
            await self.change(account_id, now, session=session)
            return True

        return await _together(self._database, work)

    async def price_list(self, now: datetime) -> dict[str, int]:
        """The prices of now, whether anybody pays them already or not."""
        newest = await self._database["prices"].find_one(
            {"begins": {"$lte": now}}, sort=[("begins", -1), ("created_at", -1), ("_id", -1)]
        )
        return {**FIRST, **(newest["credits"] if newest else {})}

    async def told_prices(self, now: datetime) -> Record | None:
        """Prices that were announced, and have not begun. There is at most one such list."""
        found = await self._database["prices"].find_one({"begins": {"$gt": now}})
        return found and {"begins": found["begins"], "credits": {**FIRST, **found["credits"]}}

    async def set_prices(self, wanted: dict[str, int], now: datetime) -> None:
        """Cheaper ones count at once. Dearer ones a week after owners could read them (FR-712).

        A list that was announced is replaced, and never one that has begun.
        """
        present, told = await self.price_list(now), await self.told_prices(now)
        waits = await self.begins() is not None  # before that, nobody knows or pays any price
        at_once = {k: min(v, present[k]) if waits else v for k, v in wanted.items()}
        lists = []
        if at_once != present:
            lists.append({"_id": uuid4(), "begins": now, "created_at": now, "credits": at_once})
        if wanted != at_once:
            known = told and all(
                wanted[kind] <= max(price, present[kind]) for kind, price in told["credits"].items()
            )
            begins = told["begins"] if told and known else now + NOTICE
            lists.append({"_id": uuid4(), "begins": begins, "created_at": now, "credits": wanted})

        async def work(session: AsyncClientSession) -> None:
            prices = self._database["prices"]
            await prices.delete_many({"begins": {"$gt": now}}, session=session)
            if lists:
                await prices.insert_many(lists, session=session)

        if told is None or told["credits"] != wanted or at_once != present:
            await _together(self._database, work)

    async def runs(
        self, account_id: UUID, now: datetime, session: AsyncClientSession | None = None
    ) -> bool:
        """Whether a plan is paid now. Its 14 days afterwards are only for stores online."""
        user = await self._database["users"].find_one(
            {"_id": account_id}, {"plan": 1}, session=session
        )
        plan = (user or {}).get("plan")
        return bool(plan and not plan["stopped"] and plan["paid_until"] > now)

    async def hold(self, part: Hold, store_id: UUID, session: AsyncClientSession) -> None:
        """In the transaction that saves the job. Raises NoPlan or NoCredits."""
        now, key = datetime.now(UTC), f"hold:{part.job_id}"
        if not await self.runs(part.account_id, now, session):
            raise NoPlan
        if not part.amount:  # free, but only with a plan
            return
        about = {"job_id": part.job_id, "on_store": store_id, "work": part.work, "by": part.by}
        purses = await self.change(
            part.account_id, now, key, lambda book: book.hold(part.amount, key, **about), session
        )
        await self._note_purses(part.job_id, purses or [], session)

    async def give_back(
        self, job: Record, session: AsyncClientSession, only: int | None = None
    ) -> None:
        """All of it, or only a part, into the purses that it came from.

        The job then says what it really cost.
        """
        taken, key = job["reserved"], f"back:{job['_id']}"
        amount = taken["credits"] if only is None else only
        kept, back = split(taken["purses"], amount)
        about = {"job_id": job["_id"], "on_store": job["store_id"], "work": job["kind"]}
        await self.change(
            taken["account_id"],
            datetime.now(UTC),
            key,
            lambda book: book.back(back, key, **about),
            session,
        )
        await self._note_purses(job["_id"], kept, session)
        if kept:
            left = {"$set": {"reserved.credits": taken["credits"] - amount}}
            await self._database["jobs"].update_one({"_id": job["_id"]}, left, session=session)

    async def _note_purses(
        self, job_id: UUID, purses: list[Record], session: AsyncClientSession
    ) -> None:
        """None in a job with a price means that everything went back."""
        await self._database["jobs"].update_one(
            {"_id": job_id}, {"$set": {"reserved.purses": purses}}, session=session
        )

    async def pack(self) -> Record | None:
        """The extra credits that are sold: how many, and what they cost."""
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        pack: Record | None = found.get("pack")
        return pack

    async def set_pack(self, pack: Record | None) -> None:
        now: Record = {"updated_at": datetime.now(UTC)}
        change = {"$set": {**now, "pack": pack}} if pack else {"$set": now, "$unset": {"pack": 1}}
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)

    async def example(self) -> UUID | None:
        """The store that shows people what they would pay for."""
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        store_id: UUID | None = found.get("example")
        return store_id

    async def set_example(self, store_id: UUID | None) -> None:
        now: Record = {"updated_at": datetime.now(UTC)}
        change: Record = (
            {"$set": {**now, "example": store_id}}
            if store_id
            else {"$set": now, "$unset": {"example": 1}}
        )
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)

    async def online_stores(self, account_id: UUID) -> list[Record]:
        """The stores of one account that everybody can open now: `id` and `name`."""
        spaces = await self._database["workspaces"].find({"owner_id": account_id}).to_list()
        names = {one["_id"]: one["name"] for one in spaces}
        query = {"workspace_id": {"$in": list(names)}, **_OPEN}
        found = await self._database["stores"].find(query).sort("created_at", 1).to_list()
        return [{"id": one["_id"], "name": names[one["workspace_id"]]} for one in found]

    async def shown_example(self) -> Record | None:
        """The example with its address and its business idea. None while it cannot be opened."""
        store_id = await self.example()
        store = store_id and await self._database["stores"].find_one({"_id": store_id, **_OPEN})
        if not store:
            return None
        space = await self._database["workspaces"].find_one({"_id": store["workspace_id"]}) or {}
        brief = await self._database["briefs"].find_one({"store_id": store_id}) or {}
        return {
            "name": space.get("name", ""),
            "public_name": store["public_name"],
            "brief": {
                name: brief.get(name) or ""
                for name in ("description", "category", "target_customers")
            },
        }

    async def next_month(self, account_id: UUID) -> Record | None:
        """The credits of a paid plan that come next."""
        return await self._database["credit_months"].find_one(
            {"account_id": account_id, "opened": False}, sort=[("begins", 1)]
        )

    async def listed(self, account_id: UUID, before: int | None, limit: int) -> list[Record]:
        """The newest changes, with the name of the store, and what became of held ones."""
        query: Record = {"account_id": account_id}
        if before is not None:
            query["turn"] = {"$lt": before}
        found = self._database["credit_changes"].find(query).sort("turn", -1)
        entries = await found.limit(limit).to_list()
        ids = list({one["on_store"] for one in entries if "on_store" in one})
        spaces = await self._database["stores"].aggregate(
            [
                {"$match": {"_id": {"$in": ids}}},
                {
                    "$lookup": {
                        "from": "workspaces",
                        "localField": "workspace_id",
                        "foreignField": "_id",
                        "as": "space",
                    }
                },
                {"$project": {"space.name": 1, "space.owner_id": 1}},
            ]
        )
        names = {
            one["_id"]: one["space"][0]["name"]
            for one in await spaces.to_list()
            if one["space"] and one["space"][0]["owner_id"] == account_id
        }
        held = [one["job_id"] for one in entries if one["what"] == "held"]
        jobs = self._database["jobs"].find({"_id": {"$in": held}}, {"settled": 1, "reserved": 1})
        states = {
            one["_id"]: "held"
            if not one.get("settled")
            else "charged"
            if one["reserved"]["purses"]
            else "back"
            for one in await jobs.to_list()
        }
        for one in entries:
            one["store"] = names.get(one.get("on_store"))
            if one["what"] == "held":  # a job goes with its store, and then nothing comes back
                one["state"] = states.get(one["job_id"], "charged")
        return entries

    async def everything(self, account_id: UUID, now: datetime) -> Record:
        """For the person's own download. All changes, the newest first."""
        book = await self.read(account_id, now)
        changes: list[Record] = []
        while more := await self.listed(account_id, changes[-1]["turn"] if changes else None, 500):
            changes += more
        months = self._database["credit_months"].find({"account_id": account_id, "opened": False})
        shown = ("at", "what", "amount", "after", "work", "store", "state", "why")
        return {
            "left": book.left,
            "purses": [
                {name: one[name] for name in ("kind", "left", "began", "until")}
                for one in book.purses
            ],
            "months": [
                {name: one[name] for name in ("amount", "begins", "ends")}
                for one in await months.sort("begins", 1).to_list()
            ],
            "changes": [
                {
                    **{name: one[name] for name in shown if one.get(name) is not None},
                    **({"by_a_helper": one["by"] != account_id} if "by" in one else {}),
                }
                for one in changes
            ],
        }

    async def low(self, account_id: UUID, now: datetime) -> int | None:
        """What is left, if that is less than 20 percent of a month of the running plan."""
        user = await self._database["users"].find_one({"_id": account_id}, {"plan": 1}) or {}
        month = (user.get("plan") or {}).get("credits", 0)
        if not month or not await self.runs(account_id, now):
            return None
        left = (await self.read(account_id, now)).left
        return left if left * 5 < month else None

    async def _is_due(self, account_id: UUID, now: datetime) -> bool:
        month = {"account_id": account_id, "opened": False, "begins": {"$lte": now}}
        over = {"_id": account_id, "purses.until": {"$lte": now}}
        return bool(
            await self._database["credits"].find_one(over, {"_id": 1})
            or await self._database["credit_months"].find_one(month, {"_id": 1})
        )

    async def due(self, now: datetime) -> list[UUID]:
        """Accounts where a month has begun or a purse has ended."""
        months = {"opened": False, "begins": {"$lte": now}}
        begun = await self._database["credit_months"].distinct("account_id", months)
        over = await self._database["credits"].distinct("_id", {"purses.until": {"$lte": now}})
        return list({*begun, *over})

    async def wrong_sums(self) -> list[UUID]:
        """Accounts whose purses are not what their list says (FR-705). It corrects nothing."""
        known = await self._database["credits"].distinct("_id")
        listed = await self._database["credit_changes"].distinct("account_id")
        return [one for one in {*known, *listed} if not await self._adds_up(one)]

    async def _adds_up(self, account_id: UUID) -> bool:
        async def work(session: AsyncClientSession) -> bool:
            record = await self._database["credits"].find_one({"_id": account_id}, session=session)
            entries = self._database["credit_changes"].find(
                {"account_id": account_id}, {"amount": 1, "after": 1, "turn": 1}, session=session
            )
            left = turn = 0
            async for one in entries.sort("turn", 1):
                left, turn = left + one["amount"], turn + 1
                if (one["after"], one["turn"]) != (left, turn):
                    return False
            kept = record or {"purses": [], "turn": 0}
            return (sum(one["left"] for one in kept["purses"]), kept["turn"]) == (left, turn)

        # In one transaction, so that no change can come between the two.
        return await _together(self._database, work)


class TrustData:
    """Who is behind a store, and what people report about it."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def set_contact(self, store_id: UUID, contact: Record) -> None:
        change = {"$set": {"contact": contact}, "$unset": {"contact_due": 1}}
        await self._database["stores"].update_one({"_id": store_id}, change)

    async def open_store(self, name: str) -> Record | None:
        """What shoppers may know about the open store at an address."""
        query = {"public_name": name, "public_access": True, **_NOT_CLOSED}
        fields = {"contact": 1, "language": 1, "public_name": 1}
        return await self._database["stores"].find_one(query, fields)

    async def add_report(self, store_id: UUID, report: Record, now: datetime) -> None:
        about = {"_id": uuid4(), "on_store": store_id, "created_at": now, "state": "new"}
        await self._database["reports"].insert_one({**report, **about})

    async def is_reported(self, store_id: UUID) -> bool:
        query = {"on_store": store_id, "state": "new"}
        return await self._database["reports"].find_one(query) is not None

    async def new_reports(self) -> list[tuple[str, list[Record]]]:
        """The address of each store with new reports, and these, the oldest first."""
        cursor = self._database["reports"].find({"state": "new"}).sort("created_at", 1)
        by_store: dict[UUID, list[Record]] = {}
        for report in await cursor.limit(1000).to_list():
            by_store.setdefault(report["on_store"], []).append(report)
        stores = await self._database["stores"].find({"_id": {"$in": [*by_store]}}).to_list()
        return [(store.get("public_name", "?"), by_store[store["_id"]]) for store in stores]

    async def decide(self, store_id: UUID, state: Literal["kept", "blocked"]) -> None:
        now = datetime.now(UTC)
        fields = {"state": state, "decided_at": now, "delete_at": now + timedelta(days=365)}
        await self._database["reports"].update_many(
            {"on_store": store_id, "state": "new"}, {"$set": fields}
        )

    async def store_named(self, name: str) -> UUID | None:
        store = await self._database["stores"].find_one({"public_name": name}, {"_id": 1})
        return store["_id"] if store else None

    async def block(self, store_id: UUID) -> None:
        await OperatorData(self._database).block_store(store_id, "It broke our rules.")
        await self.decide(store_id, "blocked")

    async def unblock(self, store_id: UUID, places: int) -> None:
        await OperatorData(self._database).unblock_store(store_id, places)

    async def people(self, store_id: UUID | None) -> list[str]:
        """The addresses of everybody whose data is in one store, or in all."""
        stores = self._database["stores"]
        ids = [store_id] if store_id else [one["_id"] for one in await stores.find().to_list()]
        spaces = await stores.distinct("workspace_id", {"_id": {"$in": ids}})
        owners = await self._database["workspaces"].distinct("owner_id", {"_id": {"$in": spaces}})
        query: Record = {"_id": {"$in": owners}} if store_id else {}
        found = set(await self._database["users"].distinct("email", query))
        for name, field_name, key in (
            ("orders", "customer_email", "store_id"),
            ("reports", "email", "on_store"),
        ):
            found |= set(await self._database[name].distinct(field_name, {key: {"$in": ids}}))
        return sorted(one for one in found if one)

    async def add_leak(self, what: str) -> None:
        leak = {"_id": uuid4(), "found_at": datetime.now(UTC), "what": what}
        await self._database["leaks"].insert_one(leak)

    async def agree(self, user_id: UUID, version: str) -> None:
        entry = {"version": version, "agreed_at": datetime.now(UTC)}
        await self._database["users"].update_one(
            {"_id": user_id, "terms.version": {"$ne": version}}, {"$push": {"terms": entry}}
        )


class RuleData:
    """What may be sold, and the questions about it (006, FR-501 to FR-503)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def all(self) -> list[Record]:
        return await self._database["rules"].find().sort("name.en", 1).to_list()

    async def save(self, rule: Record, seen: int | None) -> bool:
        """`seen` is the revision that was looked at, or None for a new one."""
        rules, revision = self._database["rules"], (seen or 0) + 1
        saved = {**rule, "revision": revision, "changed_at": datetime.now(UTC)}
        if seen is None:
            await rules.insert_one(saved)
            return True
        changed = await rules.replace_one({"_id": rule["_id"], "revision": seen}, saved)
        return changed.matched_count == 1

    async def of_store(self, store_id: UUID) -> list[Record]:
        query = {"on_store": store_id}
        return await self._database["reviews"].find(query).sort("at", 1).to_list()

    async def ask(
        self,
        store_id: UUID,
        rule_id: UUID,
        about: str,
        product_id: UUID | None,
        state: str,
        fields: Record,
    ) -> Record:
        """Begins a question, or begins it again after its rule has changed. Safe to repeat."""
        which = {
            "on_store": store_id, "rule_id": rule_id, "about": about, "product_id": product_id
        }  # fmt: skip
        gone = {"objection": "", "answer": ""}
        if "decided_at" not in fields:
            gone["decided_at"] = ""
        for _ in range(2):
            try:
                found = await self._database["reviews"].find_one_and_update(
                    which,
                    {
                        "$set": {**fields, "state": state},
                        "$unset": gone,
                        "$setOnInsert": {"_id": uuid4()},
                    },
                    upsert=True,
                    return_document=ReturnDocument.AFTER,
                )
                return cast(Record, found)
            except DuplicateKeyError:
                continue  # the same find by another request
        raise DuplicateRecord("reviews")

    async def object(self, review_id: UUID, text: str) -> bool:
        """The owner says why it is a mistake. The operator decides then."""
        changed = await self._database["reviews"].update_one(
            {"_id": review_id, "state": "refused", "objection": {"$exists": False}},
            {"$set": {"objection": text, "state": "waiting"}, "$unset": {"decided_at": ""}},
        )
        return changed.modified_count == 1

    async def waiting(self) -> list[Record]:
        """The oldest first, with what the operator needs for deciding."""
        found = self._database["reviews"].find({"state": "waiting"}).sort("at", 1).limit(200)
        entries = []
        for one in await found.to_list():
            store = await self._database["stores"].find_one({"_id": one["on_store"]}) or {}
            product = await self._database["products"].find_one({"_id": one["product_id"]})
            rule = await self._database["rules"].find_one({"_id": one["rule_id"]})
            if not store or not rule or not rule["on"] or (one["product_id"] and not product):
                continue
            entries.append(
                {
                    "id": one["_id"],
                    "store_id": one["on_store"],
                    "address": store.get("public_name"),
                    "account_id": await OperatorData(self._database).owner_of(one["on_store"]),
                    "rule": rule["name"]["en"],
                    "about": one["about"],
                    "product": product["name"] if product else None,
                    "found": one["found"],
                    "by": one["by"],
                    "objection": one.get("objection"),
                    "at": one["at"],
                }
            )
        return entries

    async def decide(self, review_id: UUID, state: str, answer: str) -> Record | None:
        """The operator's answer. None if there is no such question any more."""
        fields: Record = {"state": state, "decided_at": datetime.now(UTC)}
        if answer:
            fields["answer"] = answer
        return await self._database["reviews"].find_one_and_update(
            {"_id": review_id, "state": "waiting"},
            {"$set": fields},
            return_document=ReturnDocument.AFTER,
        )

    def store(self, store_id: UUID) -> StoreData:
        return StoreData(self._database, store_id)

    async def to_look_at(self) -> tuple[float, list[StoreData]]:
        """Every store online, if a rule has changed since the last look, and that change."""
        newest = await self._database["rules"].find_one({}, sort=[("changed_at", -1)])
        looked = await self._database["server"].find_one({"_id": "rules"}) or {"count": 0}
        change = newest["changed_at"].timestamp() if newest else 0
        if change <= looked["count"]:
            return change, []
        online = self._database["stores"].find({"public_access": True}, {"_id": 1})
        return change, [StoreData(self._database, one["_id"]) for one in await online.to_list()]

    async def looked(self, change: float) -> None:
        await self._database["server"].update_one(
            {"_id": "rules"}, {"$set": {"count": change}}, upsert=True
        )


class HelperData:
    """Invitations to help in a store, before anybody knows which one (006, FR-522)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def invitation(self, token_hash: bytes, now: datetime) -> Record | None:
        """One that can still be used, with the name of its store."""
        query = {"token_hash": token_hash, "state": "invited", "expires_at": {"$gt": now}}
        found = await self._database["helpers"].find_one(query)
        store = found and await self._database["stores"].find_one({"_id": found["store_id"]})
        if not found or not store:
            return None
        space = await self._database["workspaces"].find_one({"_id": store["workspace_id"]})
        if not space:
            return None
        return {**found, "workspace_id": space["_id"], "store": space["name"]}

    async def join(self, helper_id: UUID, token_hash: bytes, user_id: UUID) -> bool:
        """Works once."""
        changed = await self._database["helpers"].update_one(
            {"_id": helper_id, "token_hash": token_hash, "state": "invited"},
            {
                "$set": {"state": "works", "user_id": user_id, "joined_at": datetime.now(UTC)},
                "$unset": {"token_hash": "", "expires_at": ""},
            },
        )
        return changed.modified_count == 1


class DomainData:
    """Web addresses that owners have connected (006, FR-520)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def to_look_at(self) -> list[tuple[UUID, Record]]:
        found = self._database["stores"].find({"domain.state": {"$exists": True}}, {"domain": 1})
        return [(one["_id"], one["domain"]) for one in await found.to_list()]

    async def save(self, store_id: UUID, old: Record | None, new: Record | None) -> None:
        """Only if nobody changed it since. Another store may have proven the same address first."""
        same: Record = {"_id": store_id, "domain": old}
        stores = self._database["stores"]
        try:
            await stores.update_one(same, {"$set": {"domain": new}})
        except DuplicateKeyError:
            taken = {**(new or {}), "state": "waiting", "problem": "taken"}
            await stores.update_one(same, {"$set": {"domain": taken}})

    async def tell_owner(self, store_id: UUID, kind: str) -> None:
        owner_id = await OperatorData(self._database).owner_of(store_id)
        owner = await self._database["users"].find_one({"_id": owner_id}, {"email": 1})
        if owner:
            await AccessData(self._database).tell(kind, owner["email"], owner["_id"])


class OperatorData:
    """What the operator may see of all accounts and stores: counts, dates, and states.

    Every field is named here. Private content comes only from `private` and `picture`, for a store
    with a valid grant, which the routes check first.
    """

    PAGE = 25

    def __init__(self, database: Database) -> None:
        self._database = database

    async def use_code(self, step: int) -> bool:
        """False if this code, or a later one, was used already."""
        server = self._database["server"]
        try:
            changed = await server.update_one(
                {"_id": "code", "count": {"$lt": step}}, {"$set": {"count": step}}, upsert=True
            )
        except DuplicateKeyError:
            return False
        return changed.modified_count == 1 or changed.upserted_id is not None

    async def prove(self, session: bytes) -> None:
        until = datetime.now(UTC) + PROOF_LASTS
        await self._database["proofs"].update_one(
            {"_id": session}, {"$set": {"until": until}}, upsert=True
        )

    async def proved(self, session: bytes) -> bool:
        """Each use makes it last again."""
        now = datetime.now(UTC)
        changed = await self._database["proofs"].update_one(
            {"_id": session, "until": {"$gt": now}}, {"$set": {"until": now + PROOF_LASTS}}
        )
        return changed.matched_count == 1

    async def numbers(self, now: datetime) -> dict[str, int]:
        day = {"created_at": {"$gte": now - timedelta(days=1)}}
        count: dict[str, tuple[str, Record]] = {
            "accounts": ("users", {}),
            "stores": ("stores", {}),
            "online": ("stores", {"public_access": True, **_NOT_CLOSED}),
            "work": ("jobs", day),
            "failures": ("jobs", {**day, "status": "failed"}),
            "new_reports": ("reports", {"state": "new"}),
            "requests": ("stores", {"real.state": "asked"}),
            "reviews": ("reviews", {"state": "waiting"}),
            "product_reviews": ("product_reviews", {"report.state": "waiting"}),
            "plan_payments": ("plan_payments", {"state": "waiting"}),
            "checkouts": ("checkouts", {"state": "unclear"}),
        }
        found = {
            name: await self._database[place].count_documents(query)
            for name, (place, query) in count.items()
        }
        for name, more in (("plan_payments", "credit_payments"), ("checkouts", "credit_checkouts")):
            found[name] += await self._database[more].count_documents(count[name][1])
        return found

    async def accounts(self, month: str, page: int, text: str = "") -> Record:
        """The newest first."""
        query = {"email": {"$regex": re.escape(text.strip().lower())}} if text else {}
        users = self._database["users"]
        cursor = users.find(query).sort([("created_at", -1), ("_id", 1)])
        found = await cursor.skip((page - 1) * self.PAGE).limit(self.PAGE).to_list()
        total = await users.count_documents(query)
        return {"total": total, "accounts": [await self._account(one, month) for one in found]}

    async def _account(self, user: Record, month: str) -> Record:
        use = await UsageData(self._database).read(user["_id"], month)
        waiting = await LeavingData(self._database).waiting(user["_id"])
        blocked = user.get("blocked")
        return {
            "id": user["_id"],
            "email": user["email"],
            "created_at": user["created_at"],
            "confirmed": "confirmed_at" in user,
            "stores": use["stores"],
            "use": {name: use[name] for name in UsageData.COUNTED},
            "blocked": blocked["reason"] if blocked else None,
            "delete_at": waiting,
        }

    async def account(self, account_id: UUID, month: str) -> Record | None:
        user = await self._database["users"].find_one({"_id": account_id})
        if user is None:
            return None
        stores = await LeavingData(self._database)._stores_of(account_id)
        ids = {"store_id": {"$in": [one["_id"] for one in stores]}}
        jobs = self._database["jobs"].find(ids).sort("created_at", -1).limit(20)
        return {
            **await self._account(user, month),
            "limits": user.get("limits", {}),
            "plan": {name: user["plan"][name] for name in ("name", "paid_until", "stopped")}
            if "plan" in user
            else None,
            "second_step": (user.get("second_step") or {}).get("on_since"),
            "store_list": [
                {
                    "id": one["_id"],
                    "address": one.get("public_name") if one["public_access"] else None,
                    "state": one["status"],
                    "closed_for": one.get("closed_for", []),
                    "blocked": (one.get("blocked") or {}).get("reason"),
                    "created_at": one["created_at"],
                }
                for one in stores
            ],
            "work": [{name: one.get(name) for name in _JOB_SHOWN} for one in await jobs.to_list()],
        }

    async def owner_of(self, store_id: UUID) -> UUID | None:
        store = await self._database["stores"].find_one({"_id": store_id}, {"workspace_id": 1})
        space = store and await self._database["workspaces"].find_one(
            {"_id": store["workspace_id"]}, {"owner_id": 1}
        )
        return space["owner_id"] if space else None

    async def block_store(self, store_id: UUID, reason: str) -> None:
        blocked = {"reason": reason, "at": datetime.now(UTC)}
        await self._database["stores"].update_one({"_id": store_id}, {"$set": {"blocked": blocked}})
        await LeavingData(self._database).close(store_id, "operator")

    async def unblock_store(self, store_id: UUID, places: int | None) -> None:
        """It stays closed while its owner's account is blocked."""
        await self._database["stores"].update_one({"_id": store_id}, {"$unset": {"blocked": 1}})
        owner = await self.owner_of(store_id)
        user = await self._database["users"].find_one({"_id": owner}, {"blocked": 1})
        if not (user and user.get("blocked")):
            await LeavingData(self._database).lift_or_wait(store_id, "operator", places)

    async def block_account(self, account_id: UUID, reason: str) -> None:
        blocked = {"reason": reason, "at": datetime.now(UTC)}
        await self._database["users"].update_one(
            {"_id": account_id}, {"$set": {"blocked": blocked}}
        )
        leaving = LeavingData(self._database)
        for store in await leaving._stores_of(account_id):
            await leaving.close(store["_id"], "operator")

    async def unblock_account(self, account_id: UUID, places: int | None) -> None:
        """A store that was blocked by itself stays blocked."""
        await self._database["users"].update_one({"_id": account_id}, {"$unset": {"blocked": 1}})
        leaving = LeavingData(self._database)
        for store in await leaving._stores_of(account_id):
            if not store.get("blocked"):
                await leaving.lift_or_wait(store["_id"], "operator", places)

    async def set_limits(self, account_id: UUID, limits: dict[str, int]) -> None:
        change = {"$set": {"limits": limits}} if limits else {"$unset": {"limits": 1}}
        await self._database["users"].update_one({"_id": account_id}, change)

    async def normal_limits(self) -> dict[str, int]:
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        return dict(found.get("limits", {}))

    async def set_normal_limits(self, limits: dict[str, int]) -> None:
        change = {"limits": limits, "updated_at": datetime.now(UTC)}
        await self._database["settings"].update_one(
            {"_id": "owners"}, {"$set": change}, upsert=True
        )

    async def reported_reviews(self) -> list[Record]:
        """What owners have reported, the oldest first (006, FR-529)."""
        found = self._database["product_reviews"].find({"report.state": "waiting"})
        entries = []
        for one in await found.sort("report.at", 1).limit(200).to_list():
            store = await self._database["stores"].find_one({"_id": one["store_id"]}) or {}
            product = await self._database["products"].find_one({"_id": one["product_id"]}) or {}
            entries.append(
                {
                    "id": one["_id"],
                    "address": store.get("public_name"),
                    "account_id": await self.owner_of(one["store_id"]),
                    "product": product.get("name", ""),
                    "stars": one["stars"],
                    "text": one["text"],
                    "reason": one["report"]["reason"],
                    "at": one["report"]["at"],
                }
            )
        return entries

    async def decide_review(self, review_id: UUID, state: str, why: str) -> UUID | None:
        """The store, or None if this was decided already. The words of a removed one go too."""
        fields: Record = {
            "report.state": state, "report.why": why, "report.decided_at": datetime.now(UTC)
        }  # fmt: skip
        if state == "removed":
            fields |= {"state": "removed", "text": ""}
        found = await self._database["product_reviews"].find_one_and_update(
            {"_id": review_id, "report.state": "waiting"}, {"$set": fields}
        )
        return found["store_id"] if found else None

    async def reports(self) -> list[Record]:
        """New reports, together for each store. Their texts are written for the operator."""
        cursor = self._database["reports"].find({"state": "new"}).sort("created_at", 1).limit(500)
        by_store: dict[UUID, list[Record]] = {}
        for one in await cursor.to_list():
            shown = {name: one.get(name) for name in ("reason", "text", "email", "created_at")}
            shown["order"] = await self._reported_order(one)
            by_store.setdefault(one["on_store"], []).append(shown)
        stores = await self._database["stores"].find({"_id": {"$in": [*by_store]}}).to_list()
        return [
            {
                "store_id": one["_id"],
                "address": one.get("public_name"),
                "account_id": await self.owner_of(one["_id"]),
                "reports": by_store[one["_id"]],
            }
            for one in stores
        ]

    async def _reported_order(self, report: Record) -> Record | None:
        """Its steps, for judging what happened. Nothing of the shopper, and no written words."""
        if "order_number" not in report:
            return None
        query = {"store_id": report["on_store"], "number": report["order_number"]}
        order = await self._database["orders"].find_one(query, {"steps": 1, "payment": 1})
        if order is None:
            return None
        return {
            "number": report["order_number"],
            "paid": "confirmed_at" in order["payment"],
            "steps": [{name: one[name] for name in ("step", "at", "by")} for one in order["steps"]],
        }

    async def real_stores(self) -> dict[str, list[Record]]:
        """Stores that asked for real orders, the oldest first, and those that may take them."""
        found: dict[str, list[Record]] = {}
        for state in ("asked", "given"):
            cursor = self._database["stores"].find({"real.state": state}).sort("real.asked_at", 1)
            found[state] = [await self._real(one) for one in await cursor.limit(500).to_list()]
        return found

    async def _real(self, store: Record) -> Record:
        owner = await self.owner_of(store["_id"])
        user = await self._database["users"].find_one({"_id": owner}, {"email": 1}) or {}
        orders = {"store_id": store["_id"], "is_test": False}
        return {
            "store_id": store["_id"],
            "account_id": owner,
            "email": user.get("email"),
            "address": store.get("public_name") if store["public_access"] else None,
            "asked_at": store["real"].get("asked_at"),
            "orders": await self._database["orders"].count_documents(orders),
        }

    async def real_store(self, store_id: UUID) -> tuple[Record, StoreData] | None:
        """One of them, with what the operator needs for a decision."""
        store = await self._database["stores"].find_one({"_id": store_id})
        if store is None or not store.get("real"):
            return None
        about = {**await self._real(store), "real": store["real"], "contact": store.get("contact")}
        return about, StoreData(self._database, store_id)

    async def set_real(
        self, store_id: UUID, before: str, state: str, reason: str, event: Record
    ) -> bool:
        """False if the owner or another window changed it meanwhile."""
        fields: Record = {"real.state": state, "real.decided_at": datetime.now(UTC)}
        change: Record = {"$set": fields | ({"real.reason": reason} if reason else {})}
        if not reason:
            change["$unset"] = {"real.reason": 1}

        async def work(session: AsyncClientSession) -> bool:
            changed = await self._database["stores"].update_one(
                {"_id": store_id, "real.state": before}, change, session=session
            )
            if changed.modified_count:
                record = {**event, "store_id": store_id}
                await self._database["events"].insert_one(record, session=session)
            return changed.modified_count == 1

        return await _together(self._database, work)

    async def decide(self, store_id: UUID, decision: Literal["kept", "blocked"], note: str) -> None:
        await self._database["reports"].update_many(
            {"on_store": store_id, "state": "new"}, {"$set": {"note": note}}
        )
        await TrustData(self._database).decide(store_id, decision)
        if decision == "blocked":
            await self.block_store(store_id, note)

    async def grant(self, store_id: UUID, reason: str) -> datetime:
        now = datetime.now(UTC)
        until = now + timedelta(hours=1)
        await self._database["grants"].insert_one(
            {
                "_id": uuid4(),
                "on_store": store_id,
                "reason": reason,
                "created_at": now,
                "expires_at": until,
            }
        )
        return until

    async def granted(self, store_id: UUID) -> bool:
        query = {"on_store": store_id, "expires_at": {"$gt": datetime.now(UTC)}}
        return await self._database["grants"].find_one(query) is not None

    async def private(self, store_id: UUID) -> Record:
        """What an owner could need help with. Only for a store with a valid grant."""
        store = StoreData(self._database, store_id)
        about = await store.about()
        space = await self._database["workspaces"].find_one({"_id": about["workspace_id"]}) or {}
        brief = await store.find_one("briefs", {}) or {}
        brands = await store.find("brand_profiles", {}, sort=[("revision", -1)], limit=1)
        named = ("name", "tagline", "description")
        return {
            "name": space.get("name"),
            "brief": {name: brief.get(name) for name in _BRIEF_SHOWN},
            "brand": {name: brands[0].get(name) for name in named} if brands else None,
            "products": [
                {name: one[name] for name in ("name", "description", "price_minor", "status")}
                for one in await store.find("products", {}, sort=[("position", 1)])
            ],
            "changes": [
                {name: one[name] for name in ("request", "status", "created_at")}
                for one in await store.find("change_requests", {}, sort=[("created_at", -1)])
            ],
            "orders": [
                {name: one[name] for name in _ORDER_SHOWN}
                for one in await store.find("orders", {}, sort=[("number", -1)])
            ],
            "pictures": [
                {"id": one["_id"], "alt": one["alt"], "status": one["status"]}
                for one in await store.aggregate(
                    "store_images",
                    [
                        {"$match": {"data": {"$exists": True}}},
                        {"$sort": {"created_at": -1}},
                        {"$limit": 100},
                        {"$project": {"alt": 1, "status": 1}},
                    ],
                )
            ],
        }

    async def picture(self, store_id: UUID, image_id: UUID) -> bytes | None:
        image = await StoreData(self._database, store_id).find_one(
            "store_images", {"_id": image_id}
        )
        return bytes(image["data"]) if image and "data" in image else None

    async def log(self, page: int) -> Record:
        place = self._database["operator_log"]
        cursor = place.find().sort([("at", -1), ("_id", 1)])
        found = await cursor.skip((page - 1) * self.PAGE).limit(self.PAGE).to_list()
        names = ("at", "action", "account_id", "on_store", "reason")
        entries = [{name: one.get(name) for name in names} for one in found]
        return {"total": await place.count_documents({}), "entries": entries}

    async def leaks(self) -> list[Record]:
        found = await self._database["leaks"].find().sort("found_at", -1).limit(100).to_list()
        return [
            {"id": one["_id"], "notes": one.get("notes", [])}
            | {name: one[name] for name in ("found_at", "what")}
            for one in found
        ]

    async def note_on_leak(self, leak_id: UUID, text: str) -> bool:
        note = {"at": datetime.now(UTC), "text": text}
        changed = await self._database["leaks"].update_one(
            {"_id": leak_id}, {"$push": {"notes": note}}
        )
        return changed.matched_count == 1


PROOF_LASTS = timedelta(minutes=30)
UNCONFIRMED_STAYS = timedelta(days=7)
_JOB_SHOWN = ("kind", "status", "created_at", "finished_at", "error_code")
_BRIEF_SHOWN = (
    "description", "category", "target_customers", "business_name", "style", "currency",
)  # fmt: skip
_ORDER_SHOWN = (
    "number", "customer_name", "customer_email", "total_minor", "currency", "created_at",
)  # fmt: skip


class PaymentData:
    """Payments of owners to the operator, for one thing that is sold. It holds words, never money.

    Confirming one, and giving what was paid for, are saved together, and happen only once.
    """

    PAYMENTS: str
    CHECKOUTS: str
    AGREED: tuple[str, ...]  # what is written into a payment, so that later changes do not count
    BUYS: Literal["plan", "credits"]

    def __init__(self, database: Database) -> None:
        self._database = database

    async def _fulfil(
        self, paid: Record, now: datetime, until: Until | None, session: AsyncClientSession
    ) -> Record | None:
        """Gives what was paid for. Returns more for the payment, or None without an account."""
        raise NotImplementedError

    async def how_to_pay(self) -> str | None:
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        text: str | None = found.get("how_to_pay")
        return text

    async def set_how_to_pay(self, text: str) -> None:
        now: Record = {"updated_at": datetime.now(UTC)}
        change = (
            {"$set": {**now, "how_to_pay": text}}
            if text
            else {"$set": now, "$unset": {"how_to_pay": 1}}
        )
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)

    async def payments(self, account_id: UUID) -> list[Record]:
        found = self._database[self.PAYMENTS].find({"account_id": account_id})
        return await found.sort([("at", -1), ("_id", 1)]).limit(100).to_list()

    async def add_payment(self, payment: Record) -> None:
        """Raises DuplicateRecord while an earlier one waits."""
        try:
            await self._database[self.PAYMENTS].insert_one(payment)
        except DuplicateKeyError as exc:
            raise DuplicateRecord(self.PAYMENTS) from exc

    async def waiting_payments(self) -> list[Record]:
        payments = self._database[self.PAYMENTS]
        found = await payments.find({"state": "waiting"}).sort("at", 1).limit(200).to_list()
        shown = ("account_id", *self.AGREED, "reference", "at")
        entries = []
        for one in found:
            user = await self._database["users"].find_one({"_id": one["account_id"]}) or {}
            same = {"reference": one["reference"], "_id": {"$ne": one["_id"]}}
            entries.append(
                {
                    "id": one["_id"],
                    "email": user.get("email"),
                    "used_before": await payments.find_one(same) is not None,
                    **{name: one[name] for name in shown if name in one},
                }
            )
        return entries

    async def refuse(self, payment_id: UUID, why: str, now: datetime) -> Record | None:
        return await self._database[self.PAYMENTS].find_one_and_update(
            {"_id": payment_id, "state": "waiting"},
            {"$set": {"state": "refused", "why": why, "decided_at": now}},
        )

    async def confirm(
        self, payment_id: UUID, now: datetime, until: Until | None = None
    ) -> Record | None:
        """The payment and what was bought change together, and only once."""

        async def work(session: AsyncClientSession) -> Record | None:
            payments = self._database[self.PAYMENTS]
            waiting = {"_id": payment_id, "state": "waiting"}
            payment = await payments.find_one(waiting, session=session)
            given = await self._fulfil(payment, now, until, session) if payment else None
            if given is None:
                return None
            decided = {"state": "confirmed", "decided_at": now, **given}
            await payments.update_one(waiting, {"$set": decided}, session=session)
            return payment

        return await _together(self._database, work)

    async def confirm_checkout(
        self,
        checkout_id: UUID,
        states: Sequence[str],
        found: Record,
        now: datetime,
        until: Until | None = None,
    ) -> Record | None:
        """The checkout, a confirmed payment, and what was bought change together, and only once.

        `found` is what arrived. None if it was decided before, or the account is gone.
        """

        async def work(session: AsyncClientSession) -> Record | None:
            here = {"_id": checkout_id, "state": {"$in": list(states)}}
            change = {
                "$set": {**found, "state": "paid", "paid_at": now, "updated_at": now},
                "$unset": {"look_at": 1},
            }
            one = await self._database[self.CHECKOUTS].find_one_and_update(
                here, change, session=session
            )
            if one is None:
                return None
            given = await self._fulfil(one, now, until, session)
            if given is None:
                await session.abort_transaction()
                return None
            payment = {
                "_id": uuid4(),
                "account_id": one["account_id"],
                **{name: one[name] for name in self.AGREED if name in one},
                "reference": str(found.get("tx") or one.get("tx") or one["payment_id"])[:40],
                "state": "confirmed",
                "at": one["created_at"],
                "decided_at": now,
                **given,
                "by": "chainpayments",
                "checkout_id": checkout_id,
            }
            await self._database[self.PAYMENTS].insert_one(payment, session=session)
            return one

        try:
            return await _together(self._database, work)
        except DuplicateKeyError:  # the last guard: this checkout has its payment already
            return None


class PlanData(PaymentData):
    """The plans of the operator, and the one of each owner (006, FR-533 to FR-535)."""

    PAYMENTS, CHECKOUTS, BUYS = "plan_payments", "checkouts", "plan"
    AGREED = (
        "plan_id", "name", "price_minor", "currency", "months", "limits", "credits", "reserved",
    )  # fmt: skip

    async def _fulfil(
        self, paid: Record, now: datetime, until: Until | None, session: AsyncClientSession
    ) -> Record | None:
        if until is None:
            raise ValueError("A plan needs its end.")
        end = await self._begin(paid, now, until, session)
        if end is None:
            return None
        await HostingData(self._database).earn(paid, now, session)
        return {"paid_until": end}

    async def plans(self) -> list[Record]:
        found = self._database["plans"].find().sort([("price_minor", 1), ("_id", 1)])
        return await found.limit(100).to_list()

    async def add_plan(self, plan: Record) -> None:
        await self._database["plans"].insert_one(plan)

    async def change_plan(self, plan_id: UUID, plan: Record) -> bool:
        change: Record = {"$set": {**plan, "updated_at": datetime.now(UTC)}}
        if gone := {name: 1 for name in ("credits", "reserved") if name not in plan}:
            change["$unset"] = gone
        same = {"_id": plan_id, "free": False}
        return (await self._database["plans"].update_one(same, change)).matched_count == 1

    async def of(self, account_id: UUID) -> Record | None:
        user = await self._database["users"].find_one({"_id": account_id}, {"plan": 1}) or {}
        plan: Record | None = user.get("plan")
        return plan

    async def _begin(
        self,
        paid: Record,
        now: datetime,
        until: Until,
        session: AsyncClientSession,
    ) -> datetime | None:
        """Writes the plan, and that its stores have to come back. None without an account."""
        users = self._database["users"]
        user = await users.find_one({"_id": paid["account_id"]}, session=session)
        if user is None:
            return None
        old: Record | None = user.get("plan")
        end = until(old, paid["months"])
        plan: Record = {
            "name": paid["name"],
            "limits": paid["limits"],
            "since": now,
            "paid_until": end,
            "warned": [],
            "stopped": False,
            "put_back": True,
        }
        credits: int = paid.get("credits", 0)
        if credits:
            plan["credits"] = credits
        if paid.get("reserved"):
            plan["reserved"] = paid["reserved"]
        if old and not old["stopped"] and old["paid_until"] > now:
            plan["before"] = {"limits": old["limits"], "until": old["paid_until"]}
            if had := reserved_in(old, now):
                plan["before"]["reserved"] = had
        await users.update_one({"_id": user["_id"]}, {"$set": {"plan": plan}}, session=session)
        if credits:
            # The same beginning as in `paid_until` of accounts/plans.py.
            start = old["paid_until"] if old and not old["stopped"] else now
            before = old.get("credits", 0) if old else 0
            about = (paid["_id"], user["_id"], credits, paid["months"], start, now, before)
            await self._database["credit_months"].insert_many(months_of(*about), session=session)
            await CreditData(self._database).change(user["_id"], now, session=session)
        return end

    async def to_put_back(self) -> list[tuple[UUID, datetime]]:
        """Accounts whose plan has begun, and whose stores are not all back yet."""
        found = self._database["users"].find({"plan.put_back": True}, {"plan.paid_until": 1})
        return [(one["_id"], one["plan"]["paid_until"]) for one in await found.to_list()]

    async def is_back(self, account_id: UUID, until: datetime) -> None:
        """Not if something more was paid in the meantime."""
        same = {"_id": account_id, "plan.paid_until": until}
        await self._database["users"].update_one(same, {"$unset": {"plan.put_back": 1}})

    async def waiting_idea(self, account_id: UUID) -> Record | None:
        """The newest idea that was sent off, and for which no work has begun. Without a plan, the
        button for it leads to the plans, and this is how its owner finds back."""
        found: list[tuple[datetime, Record]] = []
        for store in await LeavingData(self._database)._stores_of(account_id):
            if store.get("way", "idea") == "own" or store["status"] != "draft":
                continue
            here = {"store_id": store["_id"]}
            sent = {"submitted_at": {"$type": "date"}, "summary": None}
            brief = await self._database["briefs"].find_one({**here, **sent}, {"submitted_at": 1})
            if brief is None or store.get("closed_for"):
                continue
            going = {**here, "finished_at": None}
            if await self._database["jobs"].find_one(going, {"_id": 1}):
                continue
            mine = {**here, "own": True, "status": {"$in": ["draft", "kept"]}}
            photos = await self._database["store_images"].count_documents(mine)
            about = {"workspace_id": store["workspace_id"], "photos": photos}
            found.append((brief["submitted_at"], about))
        return max(found, key=lambda one: one[0])[1] if found else None

    async def ready_store(self, account_id: UUID) -> Record | None:
        """The newest store that is built and was never online, so that its owner finds back to it
        after paying."""
        mine = {"owner_id": account_id}
        cursor = self._database["workspaces"].find(mine).sort("created_at", -1)
        for workspace in await cursor.to_list():
            ready = {"workspace_id": workspace["_id"], "status": "provisioned"}
            store = await self._database["stores"].find_one(ready)
            if store and not store.get("closed_for") and not store.get("delete_at"):
                own = store.get("way", "idea") == "own"
                return {"workspace_id": workspace["_id"], "name": workspace["name"], "own": own}
        return None

    async def grace(self) -> timedelta:
        """So long everything goes on after the end (BD-EXP-001)."""
        return timedelta(days=grace_days(await HostingData(self._database).limits()))

    async def put_back(
        self, account_id: UUID, places: int | None, *, may_wait: bool = False
    ) -> bool:
        """Opens what was closed because nobody had paid, and nothing else. Safe to repeat.

        With `may_wait`, a store without a free place stays as it is, and False is returned. It
        then comes back by itself. Otherwise its owner puts it back later.
        """
        limits = await UsageData(self._database).limits_of(account_id)
        leaving, all_back = LeavingData(self._database), True
        for store in await leaving._stores_of(account_id):
            if "unpaid" not in store.get("closed_for", []):
                continue
            share = (account_id, limits.get("online", 1))
            if may_wait:
                try:
                    all_back &= await leaving.lift(
                        store["_id"], "unpaid", places=places, owned=share
                    )
                    continue
                except LimitReached:
                    pass  # more stores than this plan has. That is for the owner to choose.
            await leaving.lift_or_wait(store["_id"], "unpaid", places, share)
        return all_back

    async def unpaid(self, now: datetime) -> list[Record]:
        """Full days for which nobody has paid, while stores had their places (FR-931)."""
        places, found = PlaceData(self._database), []
        late = self._database["users"].find(
            {"plan.paid_until": {"$lte": now}}, {"plan": 1, "email": 1}
        )
        for user in await late.sort("plan.paid_until", 1).to_list():
            plan = user["plan"]
            if plan["stopped"]:
                days = plan.get("unpaid", 0)
            else:
                days = (now - plan["paid_until"]).days if await places.has_one(user["_id"]) else 0
            if days:
                found.append({"email": user["email"], "days": days})
        return found

    async def wait_if_full(self, account_id: UUID, places: int, now: datetime) -> None:
        """What was paid for begins in any case. Without a place, they are first in line."""
        await PlaceData(self._database).wait_if_full(account_id, places, now)

    async def ending(self, before: datetime) -> list[Record]:
        query = {"plan.paid_until": {"$lte": before}, "plan.stopped": False}
        fields = {"plan": 1, "email": 1}
        return await self._database["users"].find(query, fields).to_list()

    async def _still(self, account_id: UUID, until: datetime, change: Record) -> Record | None:
        """Changes a plan only if nothing was paid in the meantime."""
        same = {"_id": account_id, "plan.paid_until": until, "plan.stopped": False}
        return await self._database["users"].find_one_and_update(same, change)

    async def warn(self, account_id: UUID, until: datetime, days: int, mail: bool) -> bool:
        """`days` before the end, or 0 at the end."""
        change = {"$addToSet": {"plan.warned": days}}
        user = await self._still(account_id, until, change)
        if user and mail:
            kind = "plan_ends" if days else "plan_late"
            await AccessData(self._database).tell(kind, user["email"], account_id)
        return user is not None

    async def warn_late(self, account_id: UUID, until: datetime, days: int, mail: bool) -> bool:
        """`days` before the stores go offline. Whoever reads this knows that the plan has ended."""
        change = {"$addToSet": {"plan.late": days, "plan.warned": 0}}
        user = await self._still(account_id, until, change)
        if user and mail:
            await AccessData(self._database).tell("plan_offline", user["email"], account_id)
        return user is not None

    async def stop(self, account_id: UUID, until: datetime, mail: bool) -> bool:
        waiting = {"account_id": account_id, "state": "waiting"}
        # A page that is only open protects nobody. Money that was seen does.
        seen = {"account_id": account_id, "state": {"$in": ["seen", "short", "unclear"]}}
        if await self._database["plan_payments"].find_one(waiting) or await self._database[
            "checkouts"
        ].find_one(seen):
            return False
        days, had_places = (await self.grace()).days, False
        # The stores first. If this is interrupted, the next round does all of it again.
        leaving = LeavingData(self._database)
        for store in await leaving._stores_of(account_id):
            if store["public_access"]:
                had_places = True
                await leaving.close(store["_id"], "unpaid")
        change = {"plan.stopped": True, "plan.unpaid": days if had_places else 0}
        user = await self._still(account_id, until, {"$set": change})
        if user is None:  # paid at this moment, so everything comes back
            await self.put_back(account_id, None)
        elif mail:
            await AccessData(self._database).tell("plan_stopped", user["email"], account_id)
        return user is not None


class HostingData:
    """What the owner allows for servers, and the book of money for them (010).

    Everybody who changes the money changes the same record, so the same cent is never used twice.
    """

    OLDEST = timedelta(hours=24)  # of the prices

    def __init__(self, database: Database) -> None:
        self._database = database

    async def limits(self, session: AsyncClientSession | None = None) -> Record:
        """Only what was decided. Nothing is filled in."""
        found = (
            await self._database["hosting_limits"].find_one({"_id": "limits"}, session=session)
            or {}
        )
        return {name: value for name, value in found.items() if name not in ("_id", "updated_at")}

    async def set_limits(self, limits: Record, now: datetime) -> None:
        """Replaces all of them. One that is missing switches buying off."""
        given = {name: value for name, value in limits.items() if value is not None}

        async def work(session: AsyncClientSession) -> None:
            old = await self.limits(session)
            on = bool(old.get("on")) and not missing(given)
            record = {**given, "on": on, "updated_at": now}
            await self._database["hosting_limits"].replace_one(
                {"_id": "limits"}, record, upsert=True, session=session
            )

        await _together(self._database, work)

    async def switch(self, on: bool, now: datetime) -> list[str]:
        """Switches buying on or off. Returns the missing decisions, and then it stays off."""

        async def work(session: AsyncClientSession) -> list[str]:
            gone = missing(await self.limits(session)) if on else []
            if not gone:
                change = {"$set": {"on": on, "updated_at": now}}
                await self._database["hosting_limits"].update_one(
                    {"_id": "limits"}, change, upsert=True, session=session
                )
            return gone

        return await _together(self._database, work)

    async def money(self, session: AsyncClientSession | None = None) -> Record:
        found = await self._database["hosting_money"].find_one({"_id": "money"}, session=session)
        return found or {"free": 0, "reserved": 0, "turn": 0}

    async def save_offers(self, record: Record) -> None:
        """Only the worker writes them."""
        await self._database["hosting_offers"].replace_one({"_id": "offers"}, record, upsert=True)

    async def save_prices(self, offers: Sequence[Offer]) -> None:
        """Newer prices, while places and systems keep their age."""
        change = {"$set": {"offers": [asdict(one) for one in offers]}}
        await self._database["hosting_offers"].update_one({"_id": "offers"}, change)

    async def offers(self, now: datetime) -> Record | None:
        """What the provider sells, or None if that is not known any more."""
        found = await self._database["hosting_offers"].find_one({"_id": "offers"})
        if found is None or not timedelta(0) <= now - found["at"] <= self.OLDEST:
            return None
        return {**found, "offers": [Offer(**one) for one in found["offers"]]}

    async def give_back(self, turn: int, now: datetime) -> bool:
        """The operator has given a plan payment back to its owner (FR-927). Safe to repeat.

        Exactly what this payment had brought is taken out, also if it was spent already. Then the
        book shows less than nothing, and nothing is bought until it is balanced. False if this
        entry is no payment.
        """
        entry = await self._database["server_money"].find_one({"turn": turn, "what": "in"})
        if entry is None:
            return False
        key, amount = f"back:{entry['payment_id']}", entry["amount"]
        about = {"payment_id": entry["payment_id"], "why": "A payment was given back."}
        await self.change(now, key, lambda book: book.back(amount, key, by="operator", **about))
        return True

    async def given_back(self) -> set[UUID]:
        found = await self._database["server_money"].distinct("payment_id", {"what": "back"})
        return set(found)

    async def sums(self, month: datetime) -> Record:
        """All entries together, and what was spent since `month` began. Read at one moment, so
        that the numbers always fit together."""

        async def work(session: AsyncClientSession) -> Record:
            now = await self.money(session)
            here = {"$cond": [{"$gte": ["$at", month]}, "$amount", 0]}
            groups: list[Record] = [
                {"$group": {"_id": "$what", "all": {"$sum": "$amount"}, "month": {"$sum": here}}}
            ]
            cursor = await self._database["server_money"].aggregate(groups, session=session)
            found = {one["_id"]: one for one in await cursor.to_list()}
            total = {what: one["all"] for what, one in found.items()}
            return {
                "came_in": total.get("in", 0) + total.get("by_hand", 0),
                "spent": total.get("spent", 0),
                "given_back": total.get("back", 0),
                "reserved": now["reserved"],
                "free": now["free"],
                "this_month": found["spent"]["month"] if "spent" in found else 0,
            }

        return await _together(self._database, work)

    async def orders(self) -> list[Record]:
        """Those that are not over come first, so that none is forgotten. Then the newest."""
        orders, still = self._database["server_orders"], {"open": {"$exists": True}}
        first = await orders.find(still).sort("created_at", -1).to_list()
        others = orders.find({"open": {"$exists": False}}).sort("created_at", -1)
        return [*first, *await others.limit(50).to_list()]

    async def waiting(self) -> list[Record]:
        """Owners who wait for room, in their turn: who has paid, and then who came first."""
        found = self._database["waiting_owners"].find().sort([("paid", -1), ("at", 1)])
        waiting = []
        for one in await found.limit(200).to_list():
            user = await self._database["users"].find_one({"_id": one["_id"]}, {"email": 1})
            if user:
                waiting.append({**one, "email": user["email"]})
        return waiting

    async def entries(self, before: int | None = None, limit: int = 50) -> list[Record]:
        """The newest first."""
        query: Record = {} if before is None else {"turn": {"$lt": before}}
        found = self._database["server_money"].find(query).sort("turn", -1)
        return await found.limit(limit).to_list()

    async def change[T](
        self,
        now: datetime,
        key: str,
        act: Callable[[Book], T],
        session: AsyncClientSession | None = None,
    ) -> T | None:
        """Does `act` in the book, unless there is an entry with this key. Then it returns None.

        Raises NotEnough, and then nothing is changed. With a session, it belongs to the transaction
        of whoever calls.
        """

        async def work(session: AsyncClientSession) -> T | None:
            entries = self._database["server_money"]
            if await entries.find_one({"key": key}, {"_id": 1}, session=session):
                return None
            old = await self.money(session)
            book = Book(now, old["free"], old["reserved"], old["turn"])
            done = act(book)
            sums = {"free": book.free, "reserved": book.reserved, "turn": book.turn}
            # The first two at the same moment both make the record, and one of them tries again.
            await self._database["hosting_money"].update_one(
                {"_id": "money"}, {"$set": sums}, upsert=True, session=session
            )
            await entries.insert_many(book.entries, session=session)
            return done

        if session is not None:
            return await work(session)
        return await _together(self._database, work)

    async def earn(self, paid: Record, now: datetime, session: AsyncClientSession) -> None:
        """The share of a plan payment that was proven or confirmed, in the same change.

        Nothing before the owner has chosen a share (BD-FIN-001), and nothing in another currency.
        """
        share = (await self.limits(session)).get("share")
        if share is None or paid["currency"] != "USD":
            return
        if amount := share_of(paid["price_minor"], share):
            key = f"in:{paid['_id']}"
            about = {"payment_id": paid["_id"], "why": f"{share} percent of a plan"}
            await self.change(now, key, lambda book: book.earn(amount, key, **about), session)


class OrderData:
    """Orders for servers, and the money that is reserved for them (010, FR-911, FR-913, FR-929).

    Whether an order is allowed is read in the same change that reserves and writes it down. So
    two requests can never use the same money, and nothing is reserved without an order.
    """

    CLAIM = timedelta(minutes=10)  # longer than any step takes

    def __init__(self, database: Database) -> None:
        self._database, self._hosting = database, HostingData(database)

    @property
    def _all(self) -> AsyncCollection[Record]:
        return self._database["server_orders"]

    async def begin(self, wanted: Wanted, offer: Offer, now: datetime) -> Began:
        """An order for a new server, if one may be made. The offer has to be read just before."""
        if offer.item_id != wanted.item_id:
            raise ValueError("This is the price of something else.")

        async def work(session: AsyncClientSession) -> Began:
            limits = await self._hosting.limits(session)
            if refusal := forbidden(limits) or await self._wrong_book(session):
                return Began("refused", (refusal,))
            if fits_nobody(offer, limits):
                return Began("refused", ("no_places",))
            if await self._all.find_one({"open": "buy"}, {"_id": 1}, session=session):
                return Began("refused", ("another_order",))
            tax, needed = limits["tax"], server_cost(offer, limits["tax"])
            free = (await self._hosting.money(session))["free"]
            if needed > free:
                return Began("refused", ("not_covered",))
            customers = await self._customers(session)
            month = await self._month(tax, now, session)
            why = in_the_way(wanted, offer, limits, month=month, customers=customers)
            order_id = uuid4()
            order: Record = {
                "_id": order_id,
                "kind": "buy",
                "open": "buy",
                "state": "waits",
                "item_id": wanted.item_id,
                "data_center_id": wanted.data_center_id,
                "template_id": wanted.template_id,
                "price": offer.price,
                "needed": needed,
                "hostname": f"sb-{order_id.hex[:12]}",
                "tries": 0,
                "created_at": now,
                "updated_at": now,
            }
            if why:
                order["why"] = " ".join(IN_THE_WAY[one] for one in why)
            else:
                order |= await self._reserve(order, now, session)
            await self._all.insert_one(order, session=session)
            return Began("waits" if why else "reserved", why, order)

        try:
            return await _together(self._database, work)
        except DuplicateKeyError:  # somebody else was faster by a moment
            return Began("refused", ("another_order",))

    async def again(self, order_id: UUID, now: datetime) -> bool:
        """The operator has looked at the new server, and says that it may be tried again."""
        found = await self._all.update_one(
            {"_id": order_id, "state": "needs_owner"},
            {
                "$set": {"state": "bought", "setups": 0, "updated_at": now},
                "$unset": {"why": 1, "look_at": 1},
            },
        )
        if found.matched_count:
            await ServerData(self._database).test_again(order_id)
        return found.matched_count == 1

    async def lacks(self, wanted: Wanted, offer: Offer, now: datetime) -> int | None:
        """What customers' money lacks for this server, in cents. None if more of it would not
        help, because something else is in the way."""

        async def work(session: AsyncClientSession) -> int | None:
            limits = await self._hosting.limits(session)
            if forbidden(limits) or await self._wrong_book(session) or fits_nobody(offer, limits):
                return None
            if await self._all.find_one({"open": "buy"}, {"_id": 1}, session=session):
                return None  # one is on its way, and its places are for those who wait
            customers = await self._customers(session)
            month = await self._month(limits["tax"], now, session)
            why = in_the_way(wanted, offer, limits, month=month, customers=customers)
            if set(why) - {"own_money"}:
                return None
            return max(0, server_cost(offer, limits["tax"]) - customers)

        return await _together(self._database, work)

    async def approve(self, order_id: UUID, needed: int, by: str, now: datetime) -> Began:
        """The operator's yes to exactly this order, for exactly the amount that they read.

        It goes past the limits, and past nothing else: not past missing money or decisions, and
        not past the switch.
        """

        async def work(session: AsyncClientSession) -> Began:
            limits = await self._hosting.limits(session)
            if refusal := forbidden(limits) or await self._wrong_book(session):
                return Began("refused", (refusal,))
            order = await self._all.find_one({"_id": order_id, "state": "waits"}, session=session)
            if order is None:
                return Began("refused", ("not_waiting",))
            if order["needed"] != needed:
                return Began("refused", ("changed",))
            missing_part = needed - await self._set_aside(order, session)
            if missing_part > (await self._hosting.money(session))["free"]:
                return Began("refused", ("not_covered",))
            change = await self._reserve(order, now, session)
            change |= {"approved_by": by, "approved_at": now, "updated_at": now}
            await self._all.update_one({"_id": order_id}, {"$set": change}, session=session)
            return Began("reserved", (), order | change)

        return await _together(self._database, work)

    async def begin_renewal(
        self, server: Record, price: int, now: datetime, *, only_look: bool = False
    ) -> Began:
        """The same conditions as for a purchase, for a server that is there (FR-913, FR-921).

        First the money is used that was reserved for it when it was bought. With `only_look`,
        nothing is written, and the answer says what would happen.
        """
        name, server_id = f"renew:{server['_id']}", server["_id"]

        async def work(session: AsyncClientSession) -> Began:
            limits = await self._hosting.limits(session)
            if refusal := forbidden(limits) or await self._wrong_book(session):
                return Began("refused", (refusal,))
            if await self._all.find_one({"open": name}, {"_id": 1}, session=session):
                return Began("refused", ("another_order",))
            needed = with_tax(price, limits["tax"])
            order_id = uuid4()
            order: Record = {
                "_id": order_id,
                "kind": "renew",
                "open": name,
                "state": "waits",
                "server_id": server_id,
                "subscription_id": server["subscription_id"],
                "item_id": server.get("name") or "server",
                "price": price,
                "needed": needed,
                "hostname": f"renew-{order_id.hex[:12]}",
                "ends_at": server["paid_until"],
                "tries": 0,
                "created_at": now,
                "updated_at": now,
            }
            missing_part = needed - await self._set_aside(order, session)
            if missing_part > (await self._hosting.money(session))["free"]:
                return Began("refused", ("not_covered",))
            month = await self._month(limits["tax"], now, session)
            found = {
                "price_above": server.get("monthly", 0) > limits["highest_price"],
                "month_above": month + needed > limits["highest_month"],
                "own_money": missing_part > max(0, await self._customers(session)),
            }
            why = tuple(one for one, is_so in found.items() if is_so)
            if only_look:
                return Began("waits" if why else "reserved", why)
            if why:
                order["why"] = " ".join(IN_THE_WAY[one] for one in why)
            else:
                order |= await self._reserve(order, now, session)
            await self._all.insert_one(order, session=session)
            return Began("waits" if why else "reserved", why, order)

        try:
            return await _together(self._database, work)
        except DuplicateKeyError:
            return Began("refused", ("another_order",))

    async def _set_aside(self, order: Record, session: AsyncClientSession) -> int:
        """What is still reserved from the purchase of the server that this order renews."""
        if order["kind"] != "renew":
            return 0
        bought = await self._all.find_one(
            {"_id": order["server_id"], "kind": "buy", "state": "done"}, session=session
        )
        return min(int((bought or {}).get("held", 0)), int(order["needed"]))

    async def any_unclear(self) -> bool:
        """Whether an order needs the operator, because nobody else can know what happened."""
        stuck = {"open": {"$exists": True}, "state": {"$in": ["unclear", "needs_owner"]}}
        return await self._all.find_one(stuck, {"_id": 1}) is not None

    async def open_renewals(self) -> list[Record]:
        query = {"kind": "renew", "open": {"$exists": True}, "state": {"$ne": "waits"}}
        return await self._all.find(query).sort("created_at", 1).to_list()

    async def open_renewal(self, server_id: UUID) -> Record | None:
        return await self._all.find_one({"open": f"renew:{server_id}"})

    async def renewed(
        self, order: Record, total: int, now: datetime, why: str | None = None
    ) -> None:
        """The bill in the book, and what was too much is free again."""

        async def work(session: AsyncClientSession) -> None:
            here = {"_id": order["_id"], "state": order["state"]}
            if await self._all.find_one(here, {"_id": 1}, session=session) is None:
                return  # the operator has decided in the meantime
            key, rest = f"spend:{order['_id']}:1", f"free:{order['_id']}"
            about = {"order_id": order["_id"], "server_id": order["server_id"]}

            def act(book: Book) -> int:
                left = book.spend(
                    total, key, order["held"], **about, **({"why": why} if why else {})
                )
                if left:
                    book.release(left, rest, **about)
                return left

            if await self._hosting.change(now, key, act, session) is None:
                return
            fields = {"state": "done", "total": total, "updated_at": now}
            change = {"$set": fields, "$unset": {"open": 1, "held": 1, "why": 1}}
            await self._all.update_one({"_id": order["_id"]}, change, session=session)

        await _together(self._database, work)

    async def claim(self, states: Sequence[str], now: datetime, name: str = "buy") -> Record | None:
        """Takes an open order for its next step, so that no other worker does the same."""
        free = [{"claimed_until": {"$exists": False}}, {"claimed_until": {"$lte": now}}]
        due = [{"look_at": {"$exists": False}}, {"look_at": {"$lte": now}}]
        return await self._all.find_one_and_update(
            {"open": name, "state": {"$in": list(states)}, "$and": [{"$or": free}, {"$or": due}]},
            {"$set": {"claimed_until": now + self.CLAIM}},
            return_document=ReturnDocument.AFTER,
        )

    async def let_go(self, order: Record, look_at: datetime) -> None:
        """Only our own claim. Another worker may have one by now, if we were too slow."""
        ours = {"_id": order["_id"], "claimed_until": order["claimed_until"]}
        change: Record = {"$unset": {"claimed_until": 1}}
        going_on = {**ours, "open": {"$exists": True}}
        await self._all.update_one(going_on, {**change, "$set": {"look_at": look_at}})
        await self._all.update_one(ours, change)  # one that is over keeps its rest

    async def sending(self, order: Record, known: list[str], now: datetime) -> bool:
        """Written down before anything is sent. True for exactly one caller."""
        found = await self._all.update_one(
            {"_id": order["_id"], "state": "reserved", "claimed_until": order["claimed_until"]},
            {
                "$set": {"state": "sending", "known": known, "sent_at": now, "updated_at": now},
                "$inc": {"tries": 1},
            },
        )
        return found.matched_count == 1

    async def move(self, order: Record, state: str, now: datetime, **fields: Any) -> None:
        """To the next state, if it is still in the one that the caller has seen."""
        change: Record = {"$set": {"state": state, "updated_at": now, **fields}}
        if state == "done":
            change["$unset"] = {"open": 1}
        await self._all.update_one({"_id": order["_id"], "state": order["state"]}, change)

    async def give_up(
        self, order: Record, state: str, why: str, now: datetime, rest: timedelta = timedelta(0)
    ) -> bool:
        """Surely nothing was bought. The money is free again in the same change.

        For as long as `rest`, no other order is made for the same need. False if the order is in
        another state by now.
        """

        async def work(session: AsyncClientSession) -> bool:
            found = await self._all.find_one_and_update(
                {"_id": order["_id"], "state": order["state"]},
                {
                    "$set": {"state": state, "why": why, "updated_at": now, "look_at": now + rest},
                    "$unset": {"open": 1, "held": 1},
                },
                session=session,
            )
            if found and (held := found.get("held")):
                key, about = f"free:{order['_id']}", {"order_id": order["_id"]}
                await self._hosting.change(
                    now, key, lambda book: book.release(held, key, **about), session
                )
            return found is not None

        return await _together(self._database, work)

    async def rests(self, now: datetime, server_id: UUID | None = None) -> bool:
        """Whether the provider or the operator has said no lately, for a new server or for the
        renewal of this one."""
        over = {"$in": ["refused", "ended"]}
        query: Record = {"kind": "buy", "state": over, "look_at": {"$gt": now}}
        if server_id:
            query |= {"kind": "renew", "server_id": server_id}
        return await self._all.find_one(query, {"_id": 1}) is not None

    async def one(self, order_id: UUID) -> Record | None:
        return await self._all.find_one({"_id": order_id})

    async def has_script(self, order: Record) -> None:
        """Written down before it is made, so that none is ever forgotten there."""
        await self._all.update_one({"_id": order["_id"]}, {"$set": {"script": True}})

    async def old_script(self) -> Record | None:
        """An order that is over, and whose script was not taken away."""
        return await self._all.find_one({"script": True, "open": {"$exists": False}})

    async def no_script(self, order: Record) -> None:
        await self._all.update_one({"_id": order["_id"]}, {"$unset": {"script": 1}})

    async def named(
        self, order_id: UUID, provider_id: int, now: datetime
    ) -> Literal["named", "known", "refused"]:
        """The operator says which server it is. Never one that was there before the order."""
        order = await self.one(order_id)
        if order is None or order["state"] != "unclear":
            return "refused"
        ours = await self._database["servers"].find_one({"provider_id": provider_id})
        if ours or str(provider_id) in order["known"]:
            return "known"
        change = {"$set": {"provider_id": provider_id, "updated_at": now}, "$unset": {"look_at": 1}}
        here = {"_id": order_id, "state": "unclear"}
        found = await self._all.update_one(here, change)
        return "named" if found.matched_count else "refused"

    async def not_there(self, order: Record, why: str) -> None:
        """The number that the operator has typed is none."""
        change = {"$set": {"why": why}, "$unset": {"provider_id": 1}}
        await self._all.update_one({"_id": order["_id"], "state": order["state"]}, change)

    async def setup_failed(self, order_id: UUID) -> int:
        """How often it has failed by now."""
        found = await self._all.find_one_and_update(
            {"_id": order_id}, {"$inc": {"setups": 1}}, return_document=ReturnDocument.AFTER
        )
        return found["setups"] if found else 0

    async def bought(
        self, order: Record, total: int, server: Record, now: datetime, why: str | None = None
    ) -> None:
        """The bill in the book, the server, and the order, all or nothing."""

        async def work(session: AsyncClientSession) -> None:
            here = {"_id": order["_id"], "state": order["state"]}
            if await self._all.find_one(here, {"_id": 1}, session=session) is None:
                return  # the operator has decided in the meantime
            key = f"spend:{order['_id']}:1"
            about = {"order_id": order["_id"], "server_id": server["_id"]}
            if why:
                about["why"] = why
            held = await self._hosting.change(
                now, key, lambda book: book.spend(total, key, order["held"], **about), session
            )
            if held is None:
                return  # this bill is in the book already
            fields = {"state": "bought", "held": held, "total": total, "updated_at": now}
            fields |= {
                name: server[name] for name in ("provider_id", "subscription_id") if name in server
            }
            change = {"$set": fields, "$unset": {"why": 1}}
            await self._all.update_one({"_id": order["_id"]}, change, session=session)
            await self._database["servers"].insert_one(server, session=session)

        await _together(self._database, work)

    async def _reserve(self, order: Record, now: datetime, session: AsyncClientSession) -> Record:
        """Returns what becomes of the order."""
        key, about = f"reserve:{order['_id']}", {"order_id": order["_id"]}
        aside = await self._set_aside(order, session)
        if aside:  # reserved already, and from now on for this order
            await self._all.update_one(
                {"_id": order["server_id"]}, {"$inc": {"held": -aside}}, session=session
            )
        if amount := order["needed"] - aside:
            await self._hosting.change(
                now, key, lambda book: book.reserve(amount, key, **about), session
            )
        return {"state": "reserved", "held": order["needed"]}

    async def _wrong_book(self, session: AsyncClientSession) -> Refusal | None:
        """A sum that the newest entry does not explain is a mistake. Then nothing is spent."""
        sums = await self._hosting.money(session)
        newest = await self._database["server_money"].find_one(
            {}, sort=[("turn", -1)], session=session
        ) or {"free_after": 0, "reserved_after": 0, "turn": 0}
        said = (newest["free_after"], newest["reserved_after"], newest["turn"])
        return None if said == (sums["free"], sums["reserved"], sums["turn"]) else "book_wrong"

    async def _customers(self, session: AsyncClientSession) -> int:
        """What is free of the money that customers have paid (BD-INF-001).

        Theirs is used first. So what is left of all is, before anything else, what the operator
        has added by hand.
        """
        free: int = (await self._hosting.money(session))["free"]
        return free - await self._sum({"what": "by_hand"}, session)

    async def _sum(self, query: Record, session: AsyncClientSession) -> int:
        """Of entries in the book."""
        steps: list[Record] = [
            {"$match": query},
            {"$group": {"_id": None, "sum": {"$sum": "$amount"}}},
        ]
        cursor = await self._database["server_money"].aggregate(steps, session=session)
        found = await cursor.to_list()
        return int(found[0]["sum"]) if found else 0

    async def _month(self, tax: int, now: datetime, session: AsyncClientSession) -> int:
        """What was spent since this month began (UTC), and what open orders will be charged."""
        begin = now.astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        spent = await self._sum({"what": "spent", "at": {"$gte": begin}}, session)
        # One with a total was charged, and so it is in the book.
        coming = {"open": {"$exists": True}, "held": {"$gt": 0}, "total": {"$exists": False}}
        orders = await self._all.find(coming, session=session).to_list()
        return spent + sum(with_tax(one["price"], tax) for one in orders)


@dataclass(frozen=True)
class Power:
    """Who has bought reserved power, and for which stores (015, FR-1415 to FR-1417)."""

    copies: int | None  # of a store with reserved power. None until the operator has decided.
    stores: Mapping[UUID, UUID]  # each store that should have it, and its owner
    owed: Mapping[UUID, int]  # for each owner, how many stores still have to get it

    def owed_to_others(self, account_id: UUID | None) -> int:
        return sum(count for one, count in self.owed.items() if one != account_id)


class PlaceData:
    """Which store is on which server (010, FR-906, FR-907).

    The store is the key of its place, so it can never have two. A store with several copies takes
    as many places, its `size` (015). While it moves, it counts on both servers. A server counts
    all of it in its own record, in the same change, so two stores can never get the last one.
    """

    def __init__(self, database: Database) -> None:
        self._database = database

    async def begin(
        self,
        most: int,
        now: datetime,
        session: AsyncClientSession | None = None,
        *,
        coming: UUID | None = None,
    ) -> None:
        """The main server, and what is online there already.

        Done again before every new place. So a store that was closed gives its place back without
        a word, and what a version without places has changed is corrected. It closes no store: if
        there are more than `most`, nothing new comes until there are fewer.

        `coming` is online from this change on, and has to ask for its place.
        """

        async def work(session: AsyncClientSession) -> None:
            servers, places = self._database["servers"], self._database["places"]
            new = {"state": "ready", "used": 0, "created_at": now}
            await servers.update_one(
                {"_id": MAIN},
                {"$set": {"most": most}, "$setOnInsert": new},
                upsert=True,
                session=session,
            )
            online = await _online(self._database, session)
            await places.delete_many(
                {"state": "used", "_id": {"$nin": list(online)}}, session=session
            )
            await places.update_many(
                {"state": "kept", "_id": {"$in": list(online)}},
                {"$set": {"state": "used"}, "$unset": {"kept_until": 1}},
                session=session,
            )
            known = set(await places.distinct("_id", {}, session=session))
            if added := online - known - {coming}:
                here = {"server_id": MAIN, "state": "used", "at": now}
                await places.insert_many([{"_id": one, **here} for one in added], session=session)
            # A move that took too long is given up. The store never left where it is.
            over = {"moving.until": {"$lte": now}}
            await places.update_many(over, {"$unset": {"moving": 1}}, session=session)
            names = [
                one["_id"] for one in await servers.find({}, {"_id": 1}, session=session).to_list()
            ]
            await self._count(names, session)

        await self._in(session, work)

    async def _count(self, names: Iterable[Any], session: AsyncClientSession) -> None:
        """How many places are taken on these servers."""
        for name in names:
            there = {"$or": [{"server_id": name}, {"moving.server_id": name}]}
            used = 0
            for one in await self._database["places"].find(there, session=session).to_list():
                used += one.get("size", 1) if one["server_id"] == name else 0
                move = one.get("moving")
                used += move["size"] if move and move["server_id"] == name else 0
            await self._database["servers"].update_one(
                {"_id": name}, {"$set": {"used": used}}, session=session
            )

    async def of(self, store_id: UUID) -> Record | None:
        return await self._database["places"].find_one({"_id": store_id})

    async def take(
        self,
        store_id: UUID,
        most: int,
        now: datetime,
        session: AsyncClientSession | None = None,
        *,
        kept: bool = False,
        waits_on: bool = False,
    ) -> UUID | str:
        """A place for a store that goes online now, or, if `kept`, soon. Raises NoRoom."""

        async def work(session: AsyncClientSession) -> UUID | str:
            await self.begin(most, now, session, coming=store_id)
            server_id = await self.keep(store_id, now, session, waits_on=waits_on)
            if not kept:
                await self.use(store_id, session)
            return server_id

        return await self._in(session, work)

    async def keep(
        self,
        store_id: UUID,
        now: datetime,
        session: AsyncClientSession | None = None,
        *,
        waits_on: bool = False,
    ) -> UUID | str:
        """Keeps a place for half an hour, and returns its server. Raises NoRoom.

        A store that runs already stays where it is, so that its new version is tested there.
        """

        async def work(session: AsyncClientSession) -> UUID | str:
            places = self._database["places"]
            await self._end_kept(now, session)
            old = await places.find_one({"_id": store_id}, session=session)
            if old and old["state"] == "used":
                return cast("UUID | str", old["server_id"])
            if old:  # its own place is free for it
                await self._remove(old, session)
            power = await self._power(now, session)
            size = await self._right_size(store_id, power, session)
            free = await self._free(now, session, size, store_id, power)
            if not free and size > 1:  # better with less power than not at all. It gets more soon.
                size, free = 1, await self._free(now, session, 1, store_id, power)
            if not free:
                raise NoRoom
            server_id = old["server_id"] if old and old["server_id"] in free else free[0]
            place = {"_id": store_id, "server_id": server_id, "state": "kept", "at": now}
            place |= {"size": size} if size > 1 else {}
            await places.insert_one({**place, "kept_until": now + KEPT}, session=session)
            if not waits_on:
                await self._end_waiting(store_id, session)
            await self._count([server_id], session)
            return cast("UUID | str", server_id)

        return await self._in(session, work)

    async def has_one(self, account_id: UUID) -> bool:
        """Whether a store of this owner has its place."""
        workspaces = await self._database["workspaces"].distinct("_id", {"owner_id": account_id})
        theirs = {"workspace_id": {"$in": workspaces}}
        stores = await self._database["stores"].distinct("_id", theirs)
        return await self._database["places"].find_one({"_id": {"$in": stores}}) is not None

    async def waits(self, account_id: UUID) -> Literal["told", "paid"] | None:
        """`paid` is first in line. `told` only wants to know when there is room."""
        found = await self._database["waiting_owners"].find_one({"_id": account_id})
        if found is None:
            return None
        return "paid" if found["paid"] else "told"

    async def ask_to_know(self, account_id: UUID, now: datetime) -> None:
        """Safe to repeat. Somebody who has paid stays first in line."""
        change = {"$setOnInsert": {"at": now, "paid": False}, "$unset": {"told_at": 1}}
        await self._database["waiting_owners"].update_one({"_id": account_id}, change, upsert=True)

    async def do_not_tell(self, account_id: UUID) -> None:
        await self._database["waiting_owners"].delete_one({"_id": account_id, "paid": False})

    async def wait_if_full(self, account_id: UUID, most: int, now: datetime) -> bool:
        """After a payment. Whoever finds no place is first in line from now on (FR-908)."""
        if await self.missing(now, most, account_id) < 0 or await self.has_one(account_id):
            return False
        await self._database["waiting_owners"].update_one(
            {"_id": account_id}, {"$setOnInsert": {"at": now}, "$set": {"paid": True}}, upsert=True
        )
        return True

    async def wait_to_publish(
        self, account_id: UUID, store_id: UUID, version_id: UUID, now: datetime
    ) -> None:
        """The owner has a plan, and wants this version online. The newest wish counts."""
        wish = {"store_id": store_id, "version_id": version_id, "at": now}
        change = {"$setOnInsert": {"at": now}, "$set": {"paid": True, "publish": wish}}
        await self._database["waiting_owners"].update_one({"_id": account_id}, change, upsert=True)

    async def waits_for(self, store_id: UUID) -> bool:
        query = {"publish.store_id": store_id}
        return await self._database["waiting_owners"].find_one(query, {"_id": 1}) is not None

    async def to_publish(self) -> list[Record]:
        """Those who came first are first."""
        found = self._database["waiting_owners"].find({"paid": True, "publish": {"$exists": True}})
        return await found.sort("at", 1).to_list()

    async def do_not_publish(self, account_id: UUID, store_id: UUID | None = None) -> None:
        """They stay in line for a place."""
        query: Record = {"_id": account_id}
        if store_id:
            query["publish.store_id"] = store_id
        await self._database["waiting_owners"].update_one(query, {"$unset": {"publish": 1}})

    async def end_waiting(self, account_id: UUID) -> None:
        await self._database["waiting_owners"].delete_one({"_id": account_id})

    async def waiting_store(
        self, account_id: UUID, store_id: UUID, now: datetime
    ) -> StoreData | None:
        """The store, if it is still theirs, and their plan is not over."""
        user = await self._database["users"].find_one({"_id": account_id}, {"plan": 1})
        store = await self._database["stores"].find_one({"_id": store_id}, {"workspace_id": 1})
        theirs = store and await self._database["workspaces"].find_one(
            {"_id": store["workspace_id"], "owner_id": account_id}, {"_id": 1}
        )
        if not user or not theirs or (user.get("plan") or {"stopped": True})["stopped"]:
            return None
        return StoreData(self._database, store_id)

    async def is_on_its_way(self, store_id: UUID) -> bool:
        """Whether a publication has begun, and is not over."""
        going = {"$in": ["queued", "running"]}
        query = {"store_id": store_id, "kind": "publish_store", "status": going}
        return await self._database["jobs"].find_one(query, {"_id": 1}) is not None

    async def tell_waiting(self, now: datetime, mail: bool) -> int:
        """Those who want to know, once each. Returns how many."""
        waiting, told = self._database["waiting_owners"], 0
        new = {"paid": False, "told_at": {"$exists": False}}
        for one in await waiting.find(new).sort("at", 1).to_list():
            # First the note, so that two workers never send two messages.
            here = {"_id": one["_id"], **new}
            if not (await waiting.update_one(here, {"$set": {"told_at": now}})).matched_count:
                continue
            told += 1
            user = await self._database["users"].find_one({"_id": one["_id"]}, {"email": 1})
            if user and mail:
                await AccessData(self._database).tell("room", user["email"], user["_id"])
        return told

    async def leave_lost(
        self, server_id: UUID, most: int, now: datetime, silent_since: datetime
    ) -> tuple[int, int]:
        """Moves the stores of a server that is gone, as far as there are free places (FR-922).

        Returns how many have moved, and how many have to wait. Shoppers never see two versions
        of a store. What is only tested there fails by itself. Reserved power goes first (015).
        """

        async def work(session: AsyncClientSession) -> tuple[int, int]:
            servers, places = self._database["servers"], self._database["places"]
            gone = {
                "_id": server_id,
                "state": {"$in": ["ready", "draining", "lost"]},
                "trouble": "silent",
                "$or": [{"seen_at": {"$lt": silent_since}}, {"seen_at": {"$exists": False}}],
            }
            found = await servers.find_one(gone, {"state": 1}, session=session)
            if found is None:
                return 0, 0  # it has answered in the meantime
            if found["state"] == "ready":  # one that is being emptied stays so
                lost = {"$set": {"state": "lost"}}
                await servers.update_one({"_id": server_id}, lost, session=session)
            await self.begin(most, now, session)
            never = {"moving.server_id": server_id}  # whoever was on the way there stays
            await places.update_many(never, {"$unset": {"moving": 1}}, session=session)
            await self._count([server_id], session)
            there = {"server_id": server_id, "state": "used"}
            stores = await places.distinct("_id", there, session=session)
            power, moved = await self._power(now, session), 0
            in_turn = await self._longest_paid_first(stores, session)
            in_turn.sort(key=lambda one: one not in power.stores)
            for store_id in in_turn:
                place = await places.find_one({"_id": store_id}, session=session) or {}
                if move := place.get("moving"):  # its copies start on a good server already
                    target, size = move["server_id"], move["size"]
                else:
                    size = await self._right_size(store_id, power, session)
                    free = await self._free(now, session, size, store_id, power)
                    if not free and size > 1:
                        size, free = 1, await self._free(now, session, 1, store_id, power)
                    if not free:
                        continue
                    target = free[0]
                await self._put(store_id, target, size, now, session)
                await self._count((server_id, target), session)
                moved += 1
            return moved, len(stores) - moved

        return await _together(self._database, work)

    async def _longest_paid_first(
        self, store_ids: list[UUID], session: AsyncClientSession
    ) -> list[UUID]:
        """Whoever has no plan comes last."""
        never, since = datetime.max.replace(tzinfo=UTC), {}
        for store_id in store_ids:
            store = await self._database["stores"].find_one(
                {"_id": store_id}, {"workspace_id": 1}, session=session
            )
            workspace = store and await self._database["workspaces"].find_one(
                {"_id": store["workspace_id"]}, {"owner_id": 1}, session=session
            )
            owner = workspace and await self._database["users"].find_one(
                {"_id": workspace["owner_id"]}, {"plan.since": 1}, session=session
            )
            since[store_id] = ((owner or {}).get("plan") or {}).get("since") or never
        return sorted(store_ids, key=lambda one: (since[one], str(one)))

    async def server_is_lost(self, store_id: UUID) -> bool:
        """Whether this store waits, because its server is gone and no other one has room."""
        place = await self.of(store_id)
        if place is None or place["state"] != "used":
            return False
        lost = {"_id": place["server_id"], "state": "lost"}
        return await self._database["servers"].find_one(lost, {"_id": 1}) is not None

    async def _put(
        self, store_id: UUID, name: Any, size: int, now: datetime, session: AsyncClientSession
    ) -> None:
        change: Record = {"$set": {"server_id": name, "at": now}, "$unset": {"moving": 1}}
        change["$set" if size > 1 else "$unset"]["size"] = size
        await self._database["places"].update_one({"_id": store_id}, change, session=session)

    async def _power(self, now: datetime, session: AsyncClientSession | None = None) -> Power:
        """What was sold, and who has not got it yet. A store that is offline counts as well."""
        found = await self._database["traffic_settings"].find_one({}, session=session) or {}
        copies: int | None = found.get("copies")
        if copies is None:
            return Power(None, {}, {})
        stores: dict[UUID, UUID] = {}
        owed: dict[UUID, int] = {}
        paid = {"plan.stopped": False, "$or": [{"plan.reserved": {"$gt": 0}},
                                               {"plan.before.reserved": {"$gt": 0}}]}  # fmt: skip
        for user in (
            await self._database["users"].find(paid, {"plan": 1}, session=session).to_list()
        ):
            count = reserved_in(user["plan"], now)
            if not count:
                continue
            workspaces = await self._database["workspaces"].distinct(
                "_id", {"owner_id": user["_id"]}, session=session
            )
            chosen = self._database["stores"].find(
                {"workspace_id": {"$in": workspaces}, "reserved_at": {"$exists": True}},
                {"_id": 1},
                session=session,
            )
            # With a smaller plan, the ones that were chosen first keep it.
            names = [
                one["_id"]
                for one in await chosen.sort([("reserved_at", 1), ("_id", 1)])
                .limit(count)
                .to_list()
            ]
            stores |= dict.fromkeys(names, user["_id"])
            have = {
                "_id": {"$in": names},
                "$or": [{"size": {"$gte": copies}}, {"moving.size": {"$gte": copies}}],
            }
            got = await self._database["places"].count_documents(have, session=session)
            owed[user["_id"]] = count - got
        return Power(copies, stores, owed)

    async def power(self, now: datetime) -> Power:
        return await self._power(now)

    async def _own_server(
        self, store_id: UUID, session: AsyncClientSession | None = None
    ) -> Record | None:
        mine = {"only_for": store_id, "state": "ready"}
        return await self._database["servers"].find_one(mine, session=session)

    async def _right_size(self, store_id: UUID, power: Power, session: AsyncClientSession) -> int:
        """How many copies this store should have."""
        if own := await self._own_server(store_id, session):
            return max(1, min(MOST_COPIES, int(own["most"])))
        return power.copies if power.copies and store_id in power.stores else 1

    async def _owner_of(self, store_id: UUID, session: AsyncClientSession) -> UUID | None:
        store = await self._database["stores"].find_one(
            {"_id": store_id}, {"workspace_id": 1}, session=session
        )
        workspace = store and await self._database["workspaces"].find_one(
            {"_id": store["workspace_id"]}, {"owner_id": 1}, session=session
        )
        return workspace["owner_id"] if workspace else None

    async def settle(self, most: int, now: datetime) -> tuple[int, int]:
        """Gives every store the copies that it should have, and takes back what has ended.

        Returns how many have changed, and how many wait for room. Each in a change of its own, so
        that one that cannot be helped stops nobody.
        """
        await self.begin(most, now)
        power, changed, waiting = await self._power(now), 0, 0
        mine = {"only_for": {"$exists": True}}
        own = set(await self._database["servers"].distinct("only_for", mine))
        for place in await self._database["places"].find({"state": "used"}).to_list():
            right = power.copies if place["_id"] in power.stores else 1
            if place["_id"] not in own and place.get("size", 1) == right:
                continue
            done = await self.settle_one(place["_id"], now)
            changed += done == "changed"
            waiting += done == "no_room"
        return changed, waiting

    async def settle_one(
        self, store_id: UUID, now: datetime, session: AsyncClientSession | None = None
    ) -> Literal["right", "changed", "no_room"]:
        """On its server if there is room, and otherwise by moving to another one. Fewer copies
        are always possible."""

        async def work(session: AsyncClientSession) -> Literal["right", "changed", "no_room"]:
            places = self._database["places"]
            here = {"_id": store_id, "state": "used"}
            place = await places.find_one(here, session=session)
            if place is None or "moving" in place:
                return "right"
            power = await self._power(now, session)
            size, has = await self._right_size(store_id, power, session), place.get("size", 1)
            name, own = place["server_id"], await self._own_server(store_id, session)
            stays = own is None or own["_id"] == name
            if stays and size == has:
                return "right"
            if stays and size < has:
                await self._put(store_id, name, size, now, session)
                await self._count([name], session)
                return "changed"
            # Two stores that want the last places touch the same servers, so one of them has to
            # look again.
            if stays and name in await self._free(now, session, size - has, store_id, power):
                await self._put(store_id, name, size, now, session)
                await self._count([name], session)
                return "changed"
            free = await self._free(now, session, size, store_id, power)
            target = own["_id"] if own and not stays else next(iter(free), None)
            if target is None or target not in free:
                return "no_room"
            await self._start_move(store_id, target, size, now, session)
            return "changed"

        return await self._in(session, work)

    async def _start_move(
        self, store_id: UUID, name: Any, size: int, now: datetime, session: AsyncClientSession
    ) -> None:
        """The store runs on where it is, until all its copies are ready there (015, R7)."""
        move = {"server_id": name, "size": size, "until": now + MOVING}
        await self._database["places"].update_one(
            {"_id": store_id}, {"$set": {"moving": move}}, session=session
        )
        await self._count([name], session)

    async def move(self, store_id: UUID, name: Any, now: datetime) -> bool:
        """Moves a busy store without reserved power. Only one is on the move at a time (R8)."""

        async def work(session: AsyncClientSession) -> bool:
            places = self._database["places"]
            if await places.find_one({"moving": {"$exists": True}}, session=session):
                return False
            here = {"_id": store_id, "state": "used", "server_id": {"$ne": name}}
            place = await places.find_one(here, session=session)
            if place is None or place.get("size", 1) > 1:
                return False
            if name not in await self._free(now, session, 1, store_id):
                return False
            await self._start_move(store_id, name, 1, now, session)
            return True

        return await _together(self._database, work)

    async def has_moved(self, store_id: UUID, name: Any, now: datetime) -> None:
        """All copies are ready there. From now on shoppers get only these."""

        async def work(session: AsyncClientSession) -> None:
            going = {"_id": store_id, "moving.server_id": name}
            place = await self._database["places"].find_one(going, session=session)
            if place is None:
                return  # it took too long, or the store went offline
            await self._put(store_id, name, place["moving"]["size"], now, session)
            await self._count((place["server_id"], name), session)

        await _together(self._database, work)

    async def stores_of(self, account_id: UUID) -> list[Record]:
        """All stores of an owner, each with its name and its place, if it is online."""
        access, found = AccessData(self._database), []
        for one in await LeavingData(self._database)._stores_of(account_id):
            place = await self._database["places"].find_one({"_id": one["_id"], "state": "used"})
            found.append({**one, "place": place, "name": await access.store_name(one["_id"]) or ""})
        return found

    async def choose(
        self, store_id: UUID, account_id: UUID, on: bool, now: datetime, stays: timedelta
    ) -> bool:
        """Which store has the reserved power that its owner bought (FR-1417).

        False if it was given less than a day ago, so that it cannot go round. Raises LimitReached
        if the plan has none left. If there is no room at this moment, the store waits for it.
        """

        async def work(session: AsyncClientSession) -> bool:
            stores = self._database["stores"]
            # Two choices at the same moment touch the same record, so one of them looks again.
            user = await self._database["users"].find_one_and_update(
                {"_id": account_id}, {"$set": {"power_changed": now}}, session=session
            )
            store = await stores.find_one({"_id": store_id}, session=session)
            if user is None or store is None:
                return False
            since = store.get("reserved_at")
            if on == (since is not None):
                return True
            if not on:
                if since and now - since < stays:
                    return False
                change: Record = {"$unset": {"reserved_at": 1}}
            else:
                plan = user.get("plan") or {"stopped": True}
                most = 0 if plan["stopped"] else reserved_in(plan, now)
                workspaces = await self._database["workspaces"].distinct(
                    "_id", {"owner_id": account_id}, session=session
                )
                theirs = {"workspace_id": {"$in": workspaces}, "reserved_at": {"$exists": True}}
                if await stores.count_documents(theirs, session=session) >= most:
                    raise LimitReached("reserved", most)
                change = {"$set": {"reserved_at": now}}
            await stores.update_one({"_id": store_id}, change, session=session)
            await self.settle_one(store_id, now, session)
            return True

        return await _together(self._database, work)

    async def reserved_sold(self, now: datetime) -> int:
        running = self._database["users"].find({"plan.stopped": False}, {"plan": 1})
        return sum(reserved_in(one["plan"], now) for one in await running.to_list())

    async def room_to_reserve(
        self,
        now: datetime,
        most: int,
        count: int = 1,
        account_id: UUID | None = None,
        *,
        fresh: bool = True,
    ) -> bool:
        """Whether reserved power for so many more stores is really there (FR-1416).

        What somebody else is paying for at this moment is kept for them. Without `fresh`, nothing
        is counted anew, for a page that everybody can open.
        """

        async def work(session: AsyncClientSession) -> bool:
            if fresh:
                await self.begin(most, now, session)
                await self._end_kept(now, session)
            power = await self._power(now, session)
            if power.copies is None:
                return False
            waiting = await self._database["waiting_owners"].count_documents(
                {"paid": True}, session=session
            )
            spare = await self._spare(now, session)
            blocks = sum(one // power.copies for one in spare.values())
            # Whoever has paid for a place comes first, and may need one of these places.
            held = power.owed_to_others(None) + -(-waiting // power.copies)
            going = {
                "plan_payments": ("waiting",),
                "checkouts": ("new", "open", "seen", "short", "unclear"),
            }
            for name, states in going.items():
                theirs = {
                    "state": {"$in": list(states)},
                    "reserved": {"$gt": 0},
                    "account_id": {"$ne": account_id},
                }
                for one in await self._database[name].find(theirs, session=session).to_list():
                    held += one["reserved"]
            return blocks - held >= count

        return await _together(self._database, work)

    async def set_copies(self, copies: int, now: datetime, most: int) -> bool:
        """How much reserved power is. False if what was sold would not fit."""

        async def work(session: AsyncClientSession) -> bool:
            settings = self._database["traffic_settings"]
            await settings.update_one(
                {"_id": "traffic"},
                {"$set": {"copies": copies, "changed_at": now}},
                upsert=True,
                session=session,
            )
            await self.begin(most, now, session)
            power = await self._power(now, session)
            shared = {"state": "ready", "only_for": {"$exists": False}}
            servers = self._database["servers"].find(shared, session=session)
            spare = {one["_id"]: one["most"] - one["used"] for one in await servers.to_list()}
            theirs = {"_id": {"$in": list(power.stores)}}
            for place in await self._database["places"].find(theirs, session=session).to_list():
                name = place["server_id"]
                if name in spare:  # where it is now counts as free for it
                    spare[name] += place.get("size", 1)
            running = self._database["users"].find(
                {"plan.stopped": False}, {"plan": 1}, session=session
            )
            sold = sum(reserved_in(one["plan"], now) for one in await running.to_list())
            if sum(one // copies for one in spare.values()) < sold:
                await session.abort_transaction()
                return False
            return True

        return await _together(self._database, work)

    async def _spare(self, now: datetime, session: AsyncClientSession) -> dict[Any, int]:
        """What is left on each server that takes stores of everybody."""
        free = (
            await self._database["servers"]
            .find({"_id": {"$in": await self._free(now, session)}}, session=session)
            .to_list()
        )
        return {one["_id"]: one["most"] - one["used"] for one in free}

    async def missing(
        self, now: datetime, most: int | None = None, account_id: UUID | None = None
    ) -> int:
        """How many owners have paid and find no place. Below 0, there is room for others.

        What was sold as reserved power is not free, except for `account_id`, who has bought it.
        First the places are counted anew. Otherwise a store that was closed could cost a server.
        `most` is for the main server, if its places may not have been written down yet.
        """

        async def work(session: AsyncClientSession) -> int:
            main = await self._database["servers"].find_one({"_id": MAIN}, session=session)
            count = most if main is None or most is not None else int(main["most"])
            if count is None:
                return 0  # nothing was ever published, so nothing is known about places
            await self.begin(count, now, session)
            await self._end_kept(now, session)
            free = {"_id": {"$in": await self._free(now, session)}}
            servers = await self._database["servers"].find(free, session=session).to_list()
            waiting = await self._database["waiting_owners"].count_documents(
                {"paid": True}, session=session
            )
            power = await self._power(now, session)
            held = power.owed_to_others(account_id) * (power.copies or 0)
            return waiting + held - sum(one["most"] - one["used"] for one in servers)

        return await _together(self._database, work)

    async def _end_waiting(self, store_id: UUID, session: AsyncClientSession) -> None:
        """Its owner has what they waited for."""
        if owner := await self._owner_of(store_id, session):
            await self._database["waiting_owners"].delete_one({"_id": owner}, session=session)

    async def _end_kept(self, now: datetime, session: AsyncClientSession) -> None:
        """Places of stores that did not start in time."""
        ended = {"state": "kept", "kept_until": {"$lte": now}}
        for one in await self._database["places"].find(ended, session=session).to_list():
            await self._remove(one, session)

    async def use(self, store_id: UUID, session: AsyncClientSession | None = None) -> bool:
        """The store has started. False if its place has ended and somebody else may have it."""
        change = {"$set": {"state": "used"}, "$unset": {"kept_until": 1}}
        found = await self._database["places"].update_one(
            {"_id": store_id}, change, session=session
        )
        return found.matched_count == 1

    async def free(
        self,
        store_id: UUID,
        session: AsyncClientSession | None = None,
        *,
        only_kept: bool = False,
    ) -> None:
        """Safe to repeat."""
        which = {"_id": store_id, **({"state": "kept"} if only_kept else {})}

        async def work(session: AsyncClientSession) -> None:
            place = await self._database["places"].find_one(which, session=session)
            if place:
                await self._remove(place, session)

        await self._in(session, work)

    async def _in[T](
        self,
        session: AsyncClientSession | None,
        work: Callable[[AsyncClientSession], Awaitable[T]],
    ) -> T:
        """In the transaction of whoever calls, or in one of its own."""
        return await (work(session) if session else _together(self._database, work))

    async def _free(
        self,
        now: datetime,
        session: AsyncClientSession,
        size: int = 1,
        store_id: UUID | None = None,
        power: Power | None = None,
    ) -> list[Any]:
        """Servers with so many places. For a store, what others bought is not free (FR-1416)."""
        ready = self._database["servers"].find({"state": "ready"}, session=session)
        servers = await ready.to_list()
        looks: dict[Any, Record] = {}
        for server in servers:
            newest = await self._database["server_looks"].find_one(
                {"server_id": server["_id"]}, sort=[("at", -1)], session=session
            )
            if newest:
                looks[server["_id"]] = newest
        found = in_order(servers, looks, now, size, store_id)
        if store_id is None:
            return found
        power = power or await self._power(now, session)
        owner = await self._owner_of(store_id, session) if power.copies else None
        owed = power.owed_to_others(owner)
        if not power.copies or not owed:
            return found
        spare = {
            one["_id"]: one["most"] - one["used"]
            for one in servers
            if takes_new(one, looks.get(one["_id"]), now)
        }
        own = {one["_id"] for one in servers if "only_for" in one}
        due = store_id in power.stores
        return [
            name
            for name in found
            if name in own or leaves_enough(spare, name, size, power.copies, owed, due=due)
        ]

    async def _remove(self, place: Record, session: AsyncClientSession) -> None:
        await self._database["places"].delete_one({"_id": place["_id"]}, session=session)
        names = {place["server_id"]}
        if "moving" in place:
            names.add(place["moving"]["server_id"])
        await self._count(names, session)


class RequestData:
    """Requests for a server that only one store uses (015, FR-1420).

    asked, offered, paid, given, ended. Only a payment that the operator has seen leads to a server.
    `open` is the store until the request is over, so there is at most one. While a store has its
    server, its owner can ask once more, for the time afterwards.
    """

    SHOWN = ("state", "created_at", "price_minor", "currency", "months", "reference", "until",
             "why", "server_id")  # fmt: skip

    def __init__(self, database: Database) -> None:
        self._database = database

    @property
    def _all(self) -> AsyncCollection[Record]:
        return self._database["server_requests"]

    async def ask(self, store_id: UUID, now: datetime) -> bool:
        """False if it was asked before."""
        new = {"_id": uuid4(), "store_id": store_id, "open": store_id, "state": "asked"}
        try:
            await self._all.insert_one({**new, "created_at": now, "updated_at": now})
        except DuplicateKeyError:
            return False
        return True

    async def newest(self, store_id: UUID) -> Record | None:
        return await self._all.find_one(
            {"store_id": store_id}, sort=[("created_at", -1), ("_id", 1)]
        )

    async def listed(self) -> list[Record]:
        """What waits for the operator first, then the newest."""
        access, found = AccessData(self._database), []
        newest = self._all.find().sort("created_at", -1).limit(100)
        for one in await newest.to_list():
            name = await access.store_seen_by_operator(one["store_id"])
            about = {key: one[key] for key in self.SHOWN if key in one}
            found.append({"id": one["_id"], "store": name, "waits": "open" in one, **about})
        found.sort(key=lambda one: not one["waits"])
        return found

    async def _change(
        self, which: Record, now: datetime, fields: Record, *gone: str
    ) -> Record | None:
        change: Record = {"$set": {**fields, "updated_at": now}}
        if gone:
            change["$unset"] = dict.fromkeys(gone, 1)
        return await self._all.find_one_and_update(
            which, change, return_document=ReturnDocument.AFTER
        )

    async def offer(self, request_id: UUID, price: Record, now: datetime) -> Record | None:
        """Not any more once the owner has said that they paid the old price."""
        here = {"_id": request_id, "state": {"$in": ["asked", "offered"]}}
        here["reference"] = {"$exists": False}
        return await self._change(here, now, {**price, "state": "offered"}, "why")

    async def refuse(self, request_id: UUID, why: str, now: datetime) -> Record | None:
        here = {"_id": request_id, "state": {"$in": ["asked", "offered"]}}
        here["reference"] = {"$exists": False}
        return await self._change(here, now, {"state": "refused", "why": why}, "open")

    async def says_paid(self, store_id: UUID, reference: str, now: datetime) -> bool:
        here = {"open": store_id, "state": "offered", "reference": {"$exists": False}}
        return await self._change(here, now, {"reference": reference}, "why") is not None

    async def paid(self, request_id: UUID, now: datetime) -> Record | None:
        """The operator has seen the money."""
        here = {"_id": request_id, "state": "offered", "reference": {"$exists": True}}
        return await self._change(here, now, {"state": "paid", "payment_id": uuid4()})

    async def not_paid(self, request_id: UUID, why: str, now: datetime) -> Record | None:
        here = {"_id": request_id, "state": "offered", "reference": {"$exists": True}}
        return await self._change(here, now, {"why": why}, "reference")

    async def give(self, request_id: UUID, server_id: UUID, now: datetime) -> Record | None:
        """An empty server, or the one that this store has. The store then moves there by itself."""

        async def work(session: AsyncClientSession) -> Record | None:
            here = {"_id": request_id, "state": "paid"}
            one = await self._all.find_one(here, session=session)
            if one is None:
                return None
            store_id, servers = one["store_id"], self._database["servers"]
            had = {"store_id": store_id, "state": "given"}
            before = await self._all.find_one(had, session=session)
            empty = {"used": 0, "only_for": {"$exists": False}}
            good = {"_id": server_id, "state": "ready", "$or": [empty, {"only_for": store_id}]}
            taken = await servers.update_one(
                good, {"$set": {"only_for": store_id}}, session=session
            )
            if not taken.matched_count:
                return None
            end = add_months(max(now, before["until"]) if before else now, one["months"])
            if before:
                ended = {"$set": {"state": "ended", "updated_at": now}}
                await self._all.update_one({"_id": before["_id"]}, ended, session=session)
                if before["server_id"] != server_id:  # its store leaves it, and then it is shared
                    old = {"_id": before["server_id"]}
                    await servers.update_one(old, {"$unset": {"only_for": 1}}, session=session)
            given = {"state": "given", "server_id": server_id, "until": end, "updated_at": now}
            await self._all.update_one(
                here, {"$set": given, "$unset": {"open": 1}}, session=session
            )
            return {**one, **given}

        return await _together(self._database, work)

    async def near_end(self, before: datetime, now: datetime) -> list[UUID]:
        """Stores whose paid time ends soon, and whose owners were not told. Each only once."""
        found = []
        soon = {"state": "given", "until": {"$lte": before}, "told_end": {"$exists": False}}
        for one in await self._all.find(soon).to_list():
            here = {"_id": one["_id"], "told_end": {"$exists": False}}
            if (await self._all.update_one(here, {"$set": {"told_end": now}})).matched_count:
                found.append(one["store_id"])
        return found

    async def end_old(self, now: datetime) -> int:
        """The store stays where it is, and from now on others may come too. Also a server whose
        store was deleted is for everybody again."""
        ended = {"$set": {"state": "ended", "updated_at": now}}
        over = await self._all.update_many({"state": "given", "until": {"$lte": now}}, ended)
        have = await self._all.distinct("server_id", {"state": "given"})
        left = {"only_for": {"$exists": True}, "_id": {"$nin": have}}
        await self._database["servers"].update_many(left, {"$unset": {"only_for": 1}})
        return over.modified_count


class ServerData:
    """How each server is doing (010, FR-905). It moves no store."""

    THERE = ("testing", "ready", "draining", "lost")  # states in which a server can answer
    NEW = ("setting_up", "testing")  # no store may go there yet
    KEEP = timedelta(days=30)

    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(
        self, name: str, address: str, memory_mb: int, most: int, now: datetime
    ) -> Record | None:
        """A server that was bought by hand. None if it is in use already.

        Its address decides its ID, so adding it twice is the same server with the same secret. One
        whose test has failed begins again.
        """
        server_id = uuid5(NAMESPACE_URL, f"store-builder/server/{address}")
        fields = {"state": "setting_up", "name": name, "memory_mb": memory_mb, "most": most}
        again = {"_id": server_id, "state": {"$in": [*self.NEW, "broken"]}, "used": 0}
        gone = {"trouble": 1, "seen_at": 1, "disk_mb": 1, "cpus": 1}
        found = await self._database["servers"].find_one_and_update(
            again, {"$set": fields, "$unset": gone}, return_document=ReturnDocument.AFTER
        )
        if found:
            return found
        record = {"_id": server_id, "address": address, "used": 0, "created_at": now, **fields}
        try:
            await self._database["servers"].insert_one(record)
        except DuplicateKeyError:
            return None
        return record

    async def new(self) -> list[Record]:
        return await self._database["servers"].find({"state": {"$in": self.NEW}}).to_list()

    async def one(self, server_id: UUID) -> Record | None:
        return await self._database["servers"].find_one({"_id": server_id})

    async def test_again(self, server_id: UUID) -> None:
        """The same server gets another chance."""
        here = {"_id": server_id, "state": "broken", "used": 0}
        change = {"$set": {"state": "setting_up"}, "$unset": {"trouble": 1}}
        await self._database["servers"].update_one(here, change)

    async def with_an_end(self) -> list[Record]:
        """Those that a provider charges for, and that are not over."""
        paid = {"subscription_id": {"$exists": True}, "paid_until": {"$exists": True}}
        return await self._database["servers"].find({**paid, "state": {"$ne": "ended"}}).to_list()

    async def ended(self, server_id: UUID) -> None:
        """Its paid time is over, and no store is there."""
        here = {"_id": server_id, "used": 0}
        await self._database["servers"].update_one(here, {"$set": {"state": "ended"}})

    async def learn(self, server_id: UUID, fields: Record) -> None:
        """What the provider said later about a server that was bought."""
        await self._database["servers"].update_one({"_id": server_id}, {"$set": fields})

    async def move(self, server_id: UUID, state: str, **fields: Any) -> None:
        """Only a new server. One that is in use has other reasons to change."""
        here = {"_id": server_id, "state": {"$in": self.NEW}}
        await self._database["servers"].update_one(here, {"$set": {"state": state, **fields}})

    async def listed(self) -> list[Record]:
        """Every server with its newest look, the main one first."""
        servers = await self._database["servers"].find().sort("created_at", 1).to_list()
        servers.sort(key=lambda one: one["_id"] != MAIN)
        for one in servers:
            look = await self._database["server_looks"].find_one(
                {"server_id": one["_id"]}, sort=[("at", -1)]
            )
            one["look"] = look or {}
        return servers

    async def turn(
        self, server_id: UUID | str, state: Literal["ready", "draining"]
    ) -> Literal["changed", "same", "refused", "missing"]:
        """Whether new stores may come. Only for a server that has passed its test."""
        servers = self._database["servers"]
        old = "draining" if state == "ready" else "ready"
        change = {"$set": {"state": state}}
        if (await servers.update_one({"_id": server_id, "state": old}, change)).matched_count:
            return "changed"
        found = await servers.find_one({"_id": server_id}, {"state": 1})
        if found is None:
            return "missing"
        return "same" if found["state"] == state else "refused"

    async def there(self) -> list[Record]:
        return await self._database["servers"].find({"state": {"$in": self.THERE}}).to_list()

    async def saw(
        self, server_id: UUID | str, look: Record, trouble: str | None, now: datetime
    ) -> None:
        """`look` is what the server said, as in contracts/runner.md."""
        numbers = {name: look[name] for name in ("memory", "disk", "load", "open")}
        # First the numbers. A server that was just seen must never be judged by older ones.
        await self._database["server_looks"].insert_one(
            {"_id": uuid4(), "server_id": server_id, "at": now, "delete_at": now + self.KEEP}
            | numbers
        )
        fields: Record = {"seen_at": now}
        if server_id == MAIN:  # the size of any other one is what was bought
            fields |= {name: look[name] for name in ("memory_mb", "disk_mb", "cpus")}
        change: Record = {"$set": fields}
        if trouble:
            fields["trouble"] = trouble
        else:
            change["$unset"] = {"trouble": 1}
        await self._change(server_id, change)
        # One that was gone is back. Stores that have moved stay where they are now.
        back = {"_id": server_id, "state": "lost"}
        await self._database["servers"].update_one(back, {"$set": {"state": "ready"}})

    async def work_of(self, since: datetime) -> dict[Any, list[int]]:
        """How busy the processors of each server were at every look since then, in percent."""
        found: dict[Any, list[int]] = {}
        looks = self._database["server_looks"].find({"at": {"$gte": since}}).sort("at", 1)
        for one in await looks.to_list():
            found.setdefault(one["server_id"], []).append(one["load"])
        return found

    async def busiest(self, since: datetime, server_id: UUID | str | None = None) -> list[Record]:
        """Stores by the work that their pages made since then, the most first (015, FR-1422)."""
        query: Record = {"minute": {"$gte": since}}
        if server_id is not None:
            there = {"server_id": server_id, "state": "used", "moving": {"$exists": False}}
            query["store_id"] = {"$in": await self._database["places"].distinct("_id", there)}
        sums = {name: {"$sum": f"${name}"} for name in ("pages", "kept", "made_ms", "waited")}
        found = await self._database["store_loads"].aggregate(
            [
                {"$match": query},
                {"$group": {"_id": "$store_id", **sums}},
                {"$sort": {"made_ms": -1, "_id": 1}},
                {"$limit": 50},
            ]
        )
        return await found.to_list()

    async def last_line(self) -> datetime | None:
        """When a visitor last had to wait in line."""
        found = await self._database["store_loads"].find_one(
            {"waited": {"$gt": 0}}, sort=[("minute", -1)]
        )
        return found["minute"] if found else None

    async def tell_once(
        self, server_id: UUID | str, what: Literal["busy", "full"], now: datetime
    ) -> bool:
        """True if the operator was not told yet since it was well the last time."""
        field = f"told_{what}"
        new = {"_id": server_id, field: {"$exists": False}}
        found = await self._database["servers"].update_one(new, {"$set": {field: now}})
        return found.matched_count == 1

    async def is_calm(self, server_id: UUID | str) -> None:
        change = {"$unset": {"told_busy": 1, "told_full": 1}}
        await self._database["servers"].update_one({"_id": server_id}, change)

    async def any_gone(self) -> bool:
        """Whether one that should be there does not answer."""
        gone = {"state": {"$in": ["ready", "draining", "lost"]}, "trouble": "silent"}
        return await self._database["servers"].find_one(gone, {"_id": 1}) is not None

    async def silent(self, server_id: UUID | str) -> None:
        await self._change(server_id, {"$set": {"trouble": "silent"}})

    async def _change(self, server_id: UUID | str, change: Record) -> None:
        here = {"_id": server_id, "state": {"$in": self.THERE}}
        await self._database["servers"].update_one(here, change)


class PurchaseData(PaymentData):
    """Extra credits that owners buy (008, FR-709, FR-710). In collections of their own, so that the
    version before never takes a purchase for a plan."""

    PAYMENTS, CHECKOUTS, BUYS = "credit_payments", "credit_checkouts", "credits"
    AGREED = ("credits", "price_minor", "currency")
    MONTHS = 12  # so long they last

    async def _fulfil(
        self, paid: Record, now: datetime, until: Until | None, session: AsyncClientSession
    ) -> Record | None:
        """Also if the plan has ended meanwhile: the money is there, and the credits wait."""
        account_id, key = paid["account_id"], f"bought:{paid['_id']}"
        if await self._database["users"].find_one({"_id": account_id}, session=session) is None:
            return None
        end = add_months(now, self.MONTHS)
        await CreditData(self._database).change(
            account_id,
            now,
            key,
            lambda book: book.add("bought", paid["credits"], end, key),
            session,
        )
        return {}


class CheckoutData:
    """Tries to pay through a payment service (007). The states are in data-model.md."""

    OPEN = ("new", "open")
    LAST = ("paid", "refused", "failed")

    def __init__(self, database: Database, buys: Literal["plan", "credits"] = "plan") -> None:
        self._database, self.buys = database, buys

    @property
    def _all(self) -> AsyncCollection[Record]:
        return self._database["checkouts" if self.buys == "plan" else "credit_checkouts"]

    async def begin(self, checkout: Record) -> None:
        """Raises DuplicateRecord while the account has another open page."""
        try:
            await self._all.insert_one(checkout)
        except DuplicateKeyError as exc:
            raise DuplicateRecord(self._all.name) from exc

    async def find(self, checkout_id: UUID) -> Record | None:
        return await self._all.find_one({"_id": checkout_id})

    async def by_payment(self, payment_id: str) -> Record | None:
        return await self._all.find_one({"payment_id": payment_id})

    async def of(self, account_id: UUID) -> list[Record]:
        """The newest first."""
        found = self._all.find({"account_id": account_id}).sort([("created_at", -1), ("_id", 1)])
        return await found.limit(100).to_list()

    async def opened(self, checkout_id: UUID, fields: Record) -> Record | None:
        change = {"$set": {**fields, "state": "open", "updated_at": datetime.now(UTC)}}
        return await self._all.find_one_and_update(
            {"_id": checkout_id, "state": "new"}, change, return_document=ReturnDocument.AFTER
        )

    async def failed(self, checkout_id: UUID) -> None:
        change = {"$set": {"state": "failed", "updated_at": datetime.now(UTC)}}
        await self._all.update_one({"_id": checkout_id, "state": "new"}, change)

    async def leave_open_one(self, account_id: UUID, now: datetime, stuck: datetime) -> None:
        """For another choice. The old page is still watched, in case somebody pays there."""
        whose = {"account_id": account_id}
        left = {"$set": {"state": "ended", "updated_at": now}}
        await self._all.update_many({**whose, "state": "open"}, left)
        # One that never got its page, because the program stopped in that moment.
        lost = {"$set": {"state": "failed", "updated_at": now}}
        await self._all.update_many({**whose, "state": "new", "created_at": {"$lt": stuck}}, lost)

    async def knock(self, query: Record, now: datetime) -> bool:
        """Somebody says that there is news. True if it is one of ours."""
        ours = await self._all.find_one(query, {"_id": 1})
        waiting = {**query, "state": {"$nin": [*self.LAST, "new"]}}
        await self._all.update_many(waiting, {"$set": {"look_at": now}})
        return ours is not None

    async def next_due(self, now: datetime, again_at: datetime) -> Record | None:
        """Takes one that has to be looked at. It is due again if nobody says how it went."""
        return await self._all.find_one_and_update(
            {"look_at": {"$lte": now}, "state": {"$nin": list(self.LAST)}},
            {"$set": {"look_at": again_at}},
            sort=[("look_at", 1)],
            return_document=ReturnDocument.AFTER,
        )

    async def saw(
        self, one: Record, fields: Record, next_look: datetime | None, now: datetime
    ) -> None:
        """What was found. A knock that came in between is not forgotten."""
        here = {"_id": one["_id"], "state": {"$nin": list(self.LAST)}}
        await self._all.update_one(here, {"$set": {**fields, "updated_at": now}})
        when: Record = {"$set": {"look_at": next_look}} if next_look else {"$unset": {"look_at": 1}}
        await self._all.update_one({**here, "look_at": one["look_at"]}, when)

    async def refuse(self, checkout_id: UUID, states: Sequence[str], why: str) -> Record | None:
        change = {
            "$set": {"state": "refused", "why": why, "updated_at": datetime.now(UTC)},
            "$unset": {"look_at": 1},
        }
        here = {"_id": checkout_id, "state": {"$in": list(states)}}
        return await self._all.find_one_and_update(here, change)

    async def listed(self) -> list[Record]:
        """For the operator: the unclear ones first, then the newest."""
        unclear = await self._all.find({"state": "unclear"}).sort("created_at", 1).to_list()
        others = self._all.find({"state": {"$ne": "unclear"}}).sort("created_at", -1)
        found = [*unclear, *await others.limit(50).to_list()]
        for one in found:
            user = await self._database["users"].find_one({"_id": one["account_id"]}, {"email": 1})
            one["email"] = user["email"] if user else None
        return found

    async def pretend(self, checkout_id: UUID, pressed: str) -> None:
        """Which button was pressed on the invented page. Nothing real ever has this."""
        change = {"$set": {"pretend": pressed, "look_at": datetime.now(UTC)}}
        waiting = {"_id": checkout_id, "state": {"$nin": [*self.LAST, "new"]}, "is_test": True}
        await self._all.update_one(waiting, change)

    async def event_seen(self, event_id: str) -> bool:
        return await self._database["payment_events"].find_one({"_id": event_id}) is not None

    async def keep_event(self, event: Record) -> None:
        try:
            await self._database["payment_events"].insert_one(event)
        except DuplicateKeyError:
            pass  # the same one arrived twice at this moment


class SignData:
    """Signs of life of the programs on the server."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def leave(self, name: str, at: datetime, trouble: list[str]) -> None:
        change = {"$set": {"at": at, "trouble": trouble}}
        await self._database["signs"].update_one({"_id": name}, change, upsert=True)

    async def read(self) -> list[tuple[str, datetime, list[str]]]:
        found = await self._database["signs"].find().to_list()
        return [(one["_id"], one["at"], one.get("trouble", [])) for one in found]


class RateData:
    """Exchange rates, one record for each day (011, FR-1013). They belong to nobody."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def newest(self) -> Record | None:
        return await self._database["exchange_rates"].find_one({}, sort=[("_id", -1)])

    async def before(self, day: str) -> Record | None:
        """The newest ones of this day or an earlier one."""
        query = {"_id": {"$lte": day}}
        return await self._database["exchange_rates"].find_one(query, sort=[("_id", -1)])

    async def save(self, record: Record) -> None:
        """Two workers may read the same day. Then it is saved once."""
        same = {"_id": record["_id"]}
        await self._database["exchange_rates"].replace_one(same, record, upsert=True)


class AnswerData:
    """Answers of the search service that are used again for a day, and how many calls were paid for
    (011, FR-1019, FR-1020). It knows no owner and no store."""

    MOST = 200
    LOOKS = 500  # a month, until the operator says something else

    def __init__(self, database: Database) -> None:
        self._database = database

    async def kept(self, name: bytes, now: datetime) -> list[Record] | None:
        """None if nobody has asked today. An empty list is an answer, too."""
        query = {"_id": name, "delete_at": {"$gt": now}}
        found = await self._database["search_answers"].find_one(query)
        return found["found"] if found else None

    async def keep(self, name: bytes, found: list[Record], until: datetime) -> None:
        change = {"$set": {"found": found[: self.MOST], "delete_at": until}}
        await self._database["search_answers"].update_one({"_id": name}, change, upsert=True)

    async def count(self, what: Literal["searches", "looks"], now: datetime) -> None:
        month = {"_id": f"{now:%Y-%m}"}
        await self._database["search_use"].update_one(month, {"$inc": {what: 1}}, upsert=True)

    async def used(self, month: str) -> Record:
        found = await self._database["search_use"].find_one({"_id": month}) or {}
        return {name: found.get(name, 0) for name in ("searches", "looks")}

    async def most_looks(self) -> int:
        """In one month, for all stores together. Searches of owners are never held up by it."""
        found = await self._database["settings"].find_one({"_id": "owners"}) or {}
        return int(found.get("looks_a_month", self.LOOKS))

    async def set_most_looks(self, most: int) -> None:
        change = {"$set": {"looks_a_month": most, "updated_at": datetime.now(UTC)}}
        await self._database["settings"].update_one({"_id": "owners"}, change, upsert=True)

    async def may_look(self, now: datetime) -> bool:
        return bool((await self.used(f"{now:%Y-%m}"))["looks"] < await self.most_looks())

    async def take_look(self, now: datetime) -> bool:
        """Counts it before it is made. False if the month is used up."""
        most = await self.most_looks()
        if most < 1:
            return False
        free = {"_id": f"{now:%Y-%m}", "looks": {"$not": {"$gte": most}}}
        try:
            await self._database["search_use"].update_one(free, {"$inc": {"looks": 1}}, upsert=True)
        except DuplicateKeyError:  # the month is there already, and it is full
            return False
        return True

    async def give_look_back(self, now: datetime) -> None:
        """The service does not charge for its own failures."""
        used = {"_id": f"{now:%Y-%m}", "looks": {"$gt": 0}}
        await self._database["search_use"].update_one(used, {"$inc": {"looks": -1}})


class LookData:
    """Finds what has to be looked at again at suppliers, in all stores, and tells their owners
    (011, FR-1014, FR-1015). What it finds is changed only through the store that it belongs to."""

    A_DAY = timedelta(hours=24)

    def __init__(self, database: Database) -> None:
        self._database = database

    async def _stores(self, now: datetime, operator: str) -> list[UUID]:
        """Those that are online, and whose owner's plan runs. The operator needs none."""
        runs = {"plan.paid_until": {"$gt": now}, "plan.stopped": False}
        whose = {"$or": [runs, {"email": operator}]} if operator else runs
        owners = [one["_id"] async for one in self._database["users"].find(whose, {"_id": 1})]
        mine = self._database["workspaces"].find({"owner_id": {"$in": owners}}, {"_id": 1})
        query = {**_OPEN, "workspace_id": {"$in": [one["_id"] async for one in mine]}}
        return [one["_id"] async for one in self._database["stores"].find(query, {"_id": 1})]

    async def due(
        self, now: datetime, added_before: datetime, provider: str, operator: str, most: int
    ) -> list[tuple[StoreData, Record]]:
        first = {"look_at": {"$exists": False}, "found_at": {"$lte": added_before}}
        found = await self._database["product_sources"].aggregate(
            [
                {
                    "$match": {
                        "store_id": {"$in": await self._stores(now, operator)},
                        "provider": provider,
                        "$or": [{"look_at": {"$lte": now}}, first],
                    }
                },
                {"$sort": {"look_at": 1, "found_at": 1, "_id": 1}},
                *_with_product("approved"),
                {"$limit": most},
                {"$unset": "product"},
            ]
        )
        return [(self._store(one), one) for one in await found.to_list()]

    def _store(self, record: Record) -> StoreData:
        return StoreData(self._database, record["store_id"])

    async def take(self, source: Record, until: datetime) -> bool:
        """False if somebody else was faster."""
        same = {"_id": source["_id"], "look_at": source.get("look_at")}  # None: there is none
        change = {"$set": {"look_at": until}}
        changed = await self._database["product_sources"].update_one(same, change)
        return bool(changed.modified_count)

    async def take_asked(self, provider: str, until: datetime) -> tuple[StoreData, Record] | None:
        """One that an owner wants to be looked at now."""
        found = await self._database["product_sources"].find_one_and_update(
            {"asking": True, "provider": provider},
            {"$set": {"look_at": until}, "$unset": {"asking": ""}},
            return_document=ReturnDocument.AFTER,
        )
        return (self._store(found), found) if found else None

    async def open_changes(self, owner_id: UUID) -> list[Record]:
        """How many each store of this owner has, by the ID of the workspace."""
        found = []
        for store in await LeavingData(self._database)._stores_of(owner_id):
            query = {"store_id": store["_id"], "open": True}
            pipeline = [{"$match": query}, *_with_product(None), {"$count": "count"}]
            counted = await self._database["source_changes"].aggregate(pipeline)
            for one in await counted.to_list():
                found.append({"store": store["workspace_id"], "count": one["count"]})
        return found

    async def tell_owners(self, now: datetime) -> int:
        """One message for everything that is new, and at most one a day. Returns how many."""
        changes = self._database["source_changes"]
        fresh = {"open": True, "told_at": {"$exists": False}}
        pipeline = [{"$match": fresh}, *_with_product(None)]
        owners: dict[UUID, list[UUID]] = {}
        for one in await (await changes.aggregate(pipeline)).to_list():
            owner = await OperatorData(self._database).owner_of(one["store_id"])
            if owner:
                owners.setdefault(owner, []).append(one["_id"])
        told = 0
        for owner_id, new in owners.items():
            stores = [one["_id"] for one in await LeavingData(self._database)._stores_of(owner_id)]
            lately = {"store_id": {"$in": stores}, "told_at": {"$gt": now - self.A_DAY}}
            user = await self._database["users"].find_one({"_id": owner_id}, {"email": 1})
            if user is None or await changes.find_one(lately):
                continue
            mark = {"_id": {"$in": new}, "told_at": {"$exists": False}}
            marked = await changes.update_many(mark, {"$set": {"told_at": now}})
            if marked.modified_count:  # and not by another worker
                about = AccessData(self._database)
                await about.tell("supplier_changed", user["email"], owner_id)
                told += 1
        return told


def _with_product(status: str | None) -> list[Record]:
    """Leaves out what belongs to a product that is not in the store any more."""
    wanted: Record = {"status": status} if status else {"status": {"$ne": "archived"}}
    return [
        {
            "$lookup": {
                "from": "products",
                "localField": "product_id",
                "foreignField": "_id",
                "pipeline": [{"$match": wanted}, {"$project": {"_id": 1}}],
                "as": "product",
            }
        },
        {"$match": {"product.0": {"$exists": True}}},
    ]


class PhotoLinkData:
    """Finds a search photo by its secret link. The search service has no other identity."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def find(self, token_hash: bytes, now: datetime) -> bytes | None:
        photo = await self._database["search_photos"].find_one(
            {"token_hash": token_hash, "link_expires_at": {"$gt": now}, "expires_at": {"$gt": now}},
            {"data": 1},
        )
        return photo["data"] if photo else None


class PublicData:
    """Finds a store by its public ID, for shoppers.

    Closed until a deployment opens it, except while that first deployment is tested.
    """

    def __init__(self, database: Database) -> None:
        self._database = database

    async def open(self, public_id: str) -> StoreData | None:
        is_open = [
            {"public_access": True, **_NOT_CLOSED},
            {"testing_until": {"$gt": datetime.now(UTC)}},
        ]
        store = await self._database["stores"].find_one({"public_id": public_id, "$or": is_open})
        return StoreData(self._database, store["_id"]) if store else None


@dataclass(frozen=True)
class Hosted:
    """One version that should be running, and where."""

    deployment_id: UUID
    version_id: UUID
    public_id: str
    live: bool  # shoppers see it. Otherwise it is being tested.
    store: StoreData
    server_id: UUID | str = MAIN
    address: str | None = None  # of another server
    copies: int = 1  # of the same version, beside each other (015)
    moving: "tuple[UUID | str, str | None, int] | None" = None  # to which server, and how many


@dataclass(frozen=True)
class Shown:
    """What shoppers get at an address."""

    deployment_id: UUID
    closed: bool


def _closed(store: Record) -> bool:
    """Its owner may test a corrected version while the store is closed."""
    reasons, until = store.get("closed_for"), store.get("testing_until")
    if not reasons:
        return False
    return not (reasons == ["owner"] and until and until > datetime.now(UTC))


class HostedData:
    """Stores that are published on our servers, across all owners. Used only to show them."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def wanted(self) -> list[Hosted]:
        """Every version of an open store that is published, and those that a job is testing.

        Each on the server where its store has a place, so a new version is tested beside the old
        one. A store from before there were places has none yet, and is on the main server.
        """
        cursor = await self._database["deployments"].aggregate(
            [
                {"$match": {"status": {"$in": _HOSTED}, "provider": "server"}},
                {"$sort": {"created_at": 1, "_id": 1}},
                *(
                    {
                        "$lookup": {
                            "from": name,
                            "localField": field,
                            "foreignField": "_id",
                            "pipeline": [
                                {"$project": {"status": 1, "public_id": 1, "closed_for": 1}}
                            ],
                            "as": field,
                        }
                    }
                    for name, field in (("jobs", "job_id"), ("stores", "store_id"))
                ),
            ]
        )
        found = await cursor.to_list()
        places = {one["_id"]: one for one in await self._database["places"].find().to_list()}
        servers = await self._database["servers"].find({}, {"address": 1}).to_list()
        addresses = {one["_id"]: one.get("address") for one in servers}

        def host(one: Record, store: Record) -> Hosted:
            place, live = places.get(store["_id"], {}), one["status"] == "live"
            name, move = place.get("server_id", MAIN), place.get("moving") if live else None
            return Hosted(
                one["_id"],
                one["version_id"],
                store["public_id"],
                live,
                StoreData(self._database, store["_id"]),
                name,
                addresses.get(name),
                place.get("size", 1) if live else 1,  # a test needs only one
                (move["server_id"], addresses.get(move["server_id"]), move["size"])
                if move
                else None,
            )

        return [
            host(one, store)
            for one in found
            for store in one["store_id"]
            if (
                not store.get("closed_for")
                if one["status"] == "live"
                else not any(job["status"] in ("failed", "cancelled") for job in one["job_id"])
            )
        ]

    async def has_moved(self, store_id: UUID, server_id: UUID | str) -> None:
        await PlaceData(self._database).has_moved(store_id, server_id, datetime.now(UTC))

    async def add_visits(self, store_id: UUID, day: str, sums: Mapping[str, int]) -> None:
        """Adds to the sums of one day, which delete themselves after 90 days."""
        ends = datetime.fromisoformat(day).replace(tzinfo=UTC) + timedelta(days=91)
        for _ in range(2):
            try:
                await self._database["visit_days"].update_one(
                    {"store_id": store_id, "day": day},
                    {"$inc": dict(sums), "$setOnInsert": {"_id": uuid4(), "delete_at": ends}},
                    upsert=True,
                )
                return
            except DuplicateKeyError:
                continue  # another one made the day in this moment

    async def add_load(self, store_id: UUID, minute: datetime, sums: Mapping[str, int]) -> None:
        """Adds to the sums of one minute, which delete themselves after a week (015)."""
        for _ in range(2):
            try:
                await self._database["store_loads"].update_one(
                    {"store_id": store_id, "minute": minute},
                    {"$inc": dict(sums), "$setOnInsert": {"_id": uuid4(), "at": minute}},
                    upsert=True,
                )
                return
            except DuplicateKeyError:
                continue  # another program made the minute in this moment

    async def find_shown(self, name: str) -> UUID | None:
        """What an address shows, unless it failed its first test there."""
        store = await self._database["stores"].find_one(
            {"public_name": name}, {"shown_deployment_id": 1}
        )
        if store is None:
            return None
        query = {"_id": store["shown_deployment_id"], "status": {"$in": _HOSTED}}
        found = await self._database["deployments"].find_one(query, {"_id": 1})
        return found["_id"] if found else None

    async def shown_at(self, name: str) -> Shown | None:
        """`find_shown` and `is_closed` in one question, for stores with many visitors (015)."""
        found = await self._database["stores"].aggregate(
            [
                {"$match": {"public_name": name}},
                {"$project": {"shown_deployment_id": 1, "closed_for": 1, "testing_until": 1}},
                {
                    "$lookup": {
                        "from": "deployments",
                        "localField": "shown_deployment_id",
                        "foreignField": "_id",
                        "pipeline": [
                            {"$match": {"status": {"$in": _HOSTED}}},
                            {"$project": {"_id": 1}},
                        ],
                        "as": "shown",
                    }
                },
            ]
        )
        stores = await found.to_list()
        if not stores or not stores[0]["shown"]:
            return None
        return Shown(stores[0]["shown"][0]["_id"], _closed(stores[0]))

    async def store_at(self, host: str) -> tuple[str, str] | None:
        """An own web address, with or without "www.", and the old one of its store."""
        wanted = {"$in": [host, host.removeprefix("www.")]}
        query = {"domain.address": wanted, "domain.state": "works"}
        store = await self._database["stores"].find_one(query, {"domain": 1, "public_name": 1})
        if store is None or "public_name" not in store:
            return None
        return store["domain"]["address"], store["public_name"]

    async def own_address(self, name: str) -> str | None:
        """Where the pages of an old address lead. Nowhere, while the own one has a problem."""
        query = {"public_name": name, "domain.state": "works", "domain.problem": None}
        store = await self._database["stores"].find_one(query, {"domain.address": 1})
        return store["domain"]["address"] if store else None

    async def is_closed(self, name: str) -> bool:
        """Whether shoppers must not see the store at this address. While its owner publishes a
        corrected version, the test may see it, as before a store's first publication."""
        store = await self._database["stores"].find_one(
            {"public_name": name}, {"closed_for": 1, "testing_until": 1}
        )
        return store is not None and _closed(store)

    async def open_shop(self, name: str) -> StoreData | None:
        """The store at an address where shoppers can order. Only a published one."""
        query = {"public_name": name, "public_access": True, "status": "live", **_NOT_CLOSED}
        store = await self._database["stores"].find_one(query, {"_id": 1})
        return StoreData(self._database, store["_id"]) if store else None

    async def any_shop(self, name: str) -> tuple[StoreData, bool] | None:
        """The store that has or had this address, and whether shoppers can visit it now.

        Only for the page of an order: a shopper who paid must find it also in a closed store.
        """
        store = await self._database["stores"].find_one({"public_name": name}, {"_id": 1})
        if store is None:
            return None
        return StoreData(self._database, store["_id"]), await self.open_shop(name) is not None

    async def show(self, deployment_id: UUID, name: str) -> bool:
        """Moves a store's address to this version. Raises DuplicateRecord if it is another's."""
        found = await self._database["deployments"].find_one({"_id": deployment_id})
        if found is None:
            return False
        # The address of a deleted store is never used again.
        if await self._database["deletions"].find_one({"address_hash": address_hash(name)}):
            raise DuplicateRecord("deletions")
        shown = {"public_name": name, "shown_deployment_id": deployment_id}
        try:
            changed = await self._database["stores"].update_one(
                {"_id": found["store_id"]}, {"$set": shown}
            )
        except DuplicateKeyError as exc:
            raise DuplicateRecord("stores") from exc
        return changed.matched_count == 1

    async def count_others(self, store_id: UUID) -> int:
        """How many other stores are online."""
        return len(await _online(self._database) - {store_id})


async def _online(database: Database, session: AsyncClientSession | None = None) -> set[UUID]:
    """The stores that shoppers can open on our own servers."""
    live = await database["deployments"].distinct(
        "store_id", {"status": "live", "provider": "server"}, session=session
    )
    open_now = database["stores"].find(
        {"_id": {"$in": live}, **_NOT_CLOSED}, {"_id": 1}, session=session
    )
    return {one["_id"] for one in await open_now.to_list()}


def address_hash(name: str) -> bytes:
    return hashlib.sha256(name.encode()).digest()


class LeavingData:
    """Closes stores, and deletes stores and accounts with all that belongs to them."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def close(self, store_id: UUID, reason: Reason, event: Record | None = None) -> bool:
        """False if it was closed for this reason already."""

        async def work(session: AsyncClientSession) -> bool:
            changed = await self._close(store_id, reason, session)
            if changed and event:
                record = {**event, "store_id": store_id}
                await self._database["events"].insert_one(record, session=session)
            return changed

        return await _together(self._database, work)

    async def _close(self, store_id: UUID, reason: Reason, session: AsyncClientSession) -> bool:
        changed = await self._database["stores"].update_one(
            {"_id": store_id, "closed_for": {"$ne": reason}},
            {"$push": {"closed_for": reason}},
            session=session,
        )
        return changed.modified_count == 1

    async def lift(
        self,
        store_id: UUID,
        reason: Reason,
        *,
        places: int | None = None,
        event: Record | None = None,
        owned: tuple[UUID, int] | None = None,
    ) -> bool:
        """Takes one reason away. False if the store would open, but all places are taken.

        `owned` is the owner and how many of their stores may be online. Raises LimitReached."""

        async def work(session: AsyncClientSession) -> bool:
            stores = self._database["stores"]
            changed = await stores.update_one(
                {"_id": store_id, "closed_for": reason},
                {"$pull": {"closed_for": reason}},
                session=session,
            )
            if changed.modified_count == 0:
                return True
            if owned:
                usage = UsageData(self._database)
                await usage.check_online(owned[0], owned[1], store_id, session)
            # Another reason may still keep it closed. Then it needs no place yet.
            if places is not None and store_id in await _online(self._database, session):
                book, now = PlaceData(self._database), datetime.now(UTC)
                await book.free(store_id, session)  # the one from before it was closed
                await book.take(store_id, places, now, session)
            if event:
                record = {**event, "store_id": store_id}
                await self._database["events"].insert_one(record, session=session)
            return True

        try:
            return await _together(self._database, work)
        except NoRoom:
            return False

    async def delete_fakes(self, now: datetime) -> int:
        """Accounts whose first link nobody opened. They never had a store or anything else."""
        old = {"waiting": True, "created_at": {"$lt": now - UNCONFIRMED_STAYS}}
        found = await self._database["users"].find(old, {"_id": 1}).to_list()

        async def delete(user_id: UUID) -> int:
            async def work(session: AsyncClientSession) -> int:
                gone = await self._database["users"].delete_one(
                    {**old, "_id": user_id}, session=session
                )
                if gone.deleted_count:  # not if it was confirmed at this moment
                    for name in ("links", "messages"):
                        await self._database[name].delete_many(
                            {"user_id": user_id}, session=session
                        )
                return gone.deleted_count

            return await _together(self._database, work)

        return sum([await delete(one["_id"]) for one in found])

    async def lift_or_wait(
        self,
        store_id: UUID,
        reason: Reason,
        places: int | None,
        owned: tuple[UUID, int] | None = None,
    ) -> None:
        """Takes the reason away. Without a free place the owner can put the store back later."""
        try:
            opened = await self.lift(store_id, reason, places=places, owned=owned)
        except LimitReached:
            opened = False
        if not opened:

            async def work(session: AsyncClientSession) -> None:
                await self._close(store_id, "owner", session)
                await self._database["stores"].update_one(
                    {"_id": store_id}, {"$pull": {"closed_for": reason}}, session=session
                )

            await _together(self._database, work)

    async def close_without_contact(self, now: datetime) -> int:
        """Closes published stores whose owner did not say in time who is behind them."""
        late = {"contact_due": {"$lte": now}, "contact": {"$exists": False}, "public_access": True}
        closed = 0
        for store in await self._database["stores"].find(late, {"_id": 1}).to_list():
            closed += await self.close(store["_id"], "contact")
        return closed

    async def waiting(self, subject_id: UUID) -> datetime | None:
        """When this store or account will be deleted, if somebody asked for it."""
        found = await self._database["deletions"].find_one(
            {"subject_id": subject_id, "state": "waiting"}
        )
        return found["due_at"] if found else None

    async def request(
        self, kind: Literal["store", "account"], subject_id: UUID, now: datetime, due: datetime
    ) -> None:
        """Closes what will be deleted at once. Raises DuplicateRecord if it was asked before."""
        entry = {
            "_id": uuid4(),
            "kind": kind,
            "subject_id": subject_id,
            "requested_at": now,
            "due_at": due,
            "state": "waiting",
        }

        async def work(session: AsyncClientSession) -> None:
            await self._database["deletions"].insert_one(entry, session=session)
            ids = (
                [subject_id]
                if kind == "store"
                else [one["_id"] for one in await self._stores_of(subject_id, session)]
            )
            for store_id in ids:
                await self._close(store_id, "deletion", session)

        try:
            await _together(self._database, work)
        except DuplicateKeyError as exc:
            raise DuplicateRecord("deletions") from exc

    async def delete_now(
        self, store_id: UUID, token_hash: bytes, user_id: UUID, now: datetime
    ) -> bool:
        """Uses the link up, closes the store, and makes it due. False if the link is over.

        The emails wait in the same change, and go out once everything is deleted.
        """
        due = now + timedelta(seconds=5)  # see the caller
        entry = {"kind": "store", "subject_id": store_id, "state": "waiting"}

        async def work(session: AsyncClientSession) -> bool:
            query = {**_usable(token_hash, now), "kind": "delete_store", "user_id": user_id}
            used = await self._database["links"].find_one_and_update(
                {**query, "on_store": store_id}, {"$set": {"used_at": now}}, session=session
            )
            if used is None:
                return False
            await self._database["deletions"].update_one(
                {**entry, "finished_at": {"$exists": False}},
                {"$set": {"due_at": due}, "$setOnInsert": {"_id": uuid4(), "requested_at": now}},
                upsert=True,
                session=session,
            )
            await self._close(store_id, "deletion", session)
            gone = {"_id": uuid4(), "kind": "store_gone", "email": used["email"]}
            gone |= {"user_id": user_id, "on_store": store_id, **_waits("store_gone", now)}
            await self._database["messages"].insert_one(gone, session=session)
            return True

        return await _together(self._database, work)

    async def gone(self, store_id: UUID, now: datetime) -> bool:
        """Deletes a store that a backup from before has brought back. False if it is not here."""
        there = await self._database["stores"].find_one({"_id": store_id}, {"_id": 1})
        entry: Record = {"kind": "store", "subject_id": store_id, "state": "waiting"}
        await self._database["deletions"].update_one(
            entry,
            {"$setOnInsert": {"_id": uuid4(), "requested_at": now, "due_at": now}},
            upsert=True,
        )
        waiting = await self._database["deletions"].find_one(entry)
        if waiting:
            await self._delete(waiting)
        return there is not None

    async def withdraw(self, subject_id: UUID) -> bool:
        """The stores stay offline until their owner puts them back. False if it is too late."""

        async def work(session: AsyncClientSession) -> bool:
            changed = await self._database["deletions"].update_one(
                {"subject_id": subject_id, "state": "waiting", "finished_at": {"$exists": False}},
                {"$set": {"state": "withdrawn", "finished_at": datetime.now(UTC)}},
                session=session,
            )
            if changed.modified_count == 0:
                return False
            own = await self._database["stores"].find_one({"_id": subject_id}, session=session)
            for store in [own] if own else await self._stores_of(subject_id, session):
                await self._settle(store, session)
            return True

        return await _together(self._database, work)

    async def _settle(self, store: Record, session: AsyncClientSession) -> None:
        """Makes the store agree with what was asked for."""
        workspace = await self._database["workspaces"].find_one(
            {"_id": store["workspace_id"]}, session=session
        )
        subjects = [store["_id"], *([workspace["owner_id"]] if workspace else [])]
        asked = await self._database["deletions"].find_one(
            {"subject_id": {"$in": subjects}, "state": "waiting"}, session=session
        )
        reasons = store.get("closed_for") or []
        if asked and "deletion" not in reasons:
            await self._close(store["_id"], "deletion", session)
        elif not asked and "deletion" in reasons:
            left = [one for one in reasons if one != "deletion"]
            if store["public_access"] and "owner" not in left:
                left.append("owner")
            await self._database["stores"].update_one(
                {"_id": store["_id"]}, {"$set": {"closed_for": left}}, session=session
            )

    async def _stores_of(
        self, owner_id: UUID, session: AsyncClientSession | None = None
    ) -> list[Record]:
        mine = await (
            self._database["workspaces"].find({"owner_id": owner_id}, session=session).to_list()
        )
        ids = [one["_id"] for one in mine]
        query = {"workspace_id": {"$in": ids}}
        return await self._database["stores"].find(query, session=session).to_list()

    async def stores_of(self, owner_id: UUID) -> list[StoreData]:
        return [StoreData(self._database, one["_id"]) for one in await self._stores_of(owner_id)]

    async def forget_shopper(self, store_id: UUID, number: int, event: Record) -> bool:
        """Removes the shopper's details from one order. False if there is no such order."""
        now = datetime.now(UTC)

        async def work(session: AsyncClientSession) -> bool:
            order = await self._database["orders"].find_one(
                {"store_id": store_id, "number": number}, session=session
            )
            if order is None:
                return False
            if order["details_until"] is None:
                return True  # already gone
            await self._forget_now([order["_id"]], now, session)
            record = {**event, "store_id": store_id}
            await self._database["events"].insert_one(record, session=session)
            return True

        return await _together(self._database, work)

    async def forget_customer(self, store_id: UUID, number: int, event: Record) -> int:
        """The same for every order of the same person. Returns how many."""
        now = datetime.now(UTC)
        orders = self._database["orders"]

        async def work(session: AsyncClientSession) -> int:
            this = {"store_id": store_id, "number": number, "details_until": {"$gt": now}}
            order = await orders.find_one(this, session=session)
            # Real orders are of one person by the phone number, and tests by the email address.
            key = "customer_email" if order and order["is_test"] else "customer_phone"
            if order is None or order[key] is None:
                return 0
            same = {"store_id": store_id, "is_test": order["is_test"], key: order[key]}
            found = await orders.find(same, {"_id": 1}, session=session).to_list()
            await self._forget_now([one["_id"] for one in found], now, session)
            details = {**event["details"], "orders": len(found)}
            record = {**event, "details": details, "store_id": store_id}
            await self._database["events"].insert_one(record, session=session)
            return len(found)

        return await _together(self._database, work)

    async def _forget_now(
        self, order_ids: list[UUID], now: datetime, session: AsyncClientSession
    ) -> None:
        """With a record for each, so that a restored backup does not bring the names back."""
        entries = []
        for order_id in order_ids:
            await self._forget(order_id, session)
            entries.append(
                {
                    "_id": uuid4(),
                    "kind": "shopper",
                    "subject_id": order_id,
                    "requested_at": now,
                    "due_at": now,
                    "state": "finished",
                    "finished_at": now,
                }
            )
        await self._database["deletions"].insert_many(entries, session=session)

    async def _forget(self, order_id: UUID, session: AsyncClientSession | None = None) -> None:
        photos = self._database["request_photos"]
        await photos.delete_many({"order_id": order_id}, session=session)
        await self._database["orders"].update_one({"_id": order_id}, _NO_SHOPPER, session=session)

    async def delete_due(self, now: datetime) -> int:
        """Deletes what has waited long enough. Safe to repeat after a stop at any place."""
        done = 0
        query = {"state": "waiting", "due_at": {"$lte": now}}
        for entry in await self._database["deletions"].find(query).to_list():
            try:
                done += await self._delete(entry)
            except Exception:  # the others do not have to wait for this one
                logger.exception("could not delete", extra={"deletion_id": entry["_id"]})
        return done

    async def _delete(self, entry: Record) -> bool:
        # From this moment on nobody can change their mind. False if somebody just did.
        begun = await self._database["deletions"].update_one(
            {"_id": entry["_id"], "state": "waiting"}, {"$set": {"finished_at": datetime.now(UTC)}}
        )
        if begun.matched_count == 0:
            return False
        if entry["kind"] == "store":
            store = await self._database["stores"].find_one({"_id": entry["subject_id"]})
            if store and store.get("public_name"):  # remembered before anything is gone
                await self._note(entry, address_hash=address_hash(store["public_name"]))
        await self._delete_again(entry)
        await self._note(entry, state="finished", finished_at=datetime.now(UTC))
        return True

    async def _note(self, entry: Record, **fields: Any) -> None:
        await self._database["deletions"].update_one({"_id": entry["_id"]}, {"$set": fields})

    async def _delete_again(self, entry: Record) -> None:
        remove = {
            "store": self._delete_store,
            "account": self._delete_account,
            "shopper": self._forget,
        }
        await remove[entry["kind"]](entry["subject_id"])

    async def _delete_account(self, user_id: UUID) -> None:
        for store in await self._stores_of(user_id):
            # Each store gets an entry of its own, which keeps its address from being used again.
            now = datetime.now(UTC)
            entry: Record = {"kind": "store", "subject_id": store["_id"], "state": "waiting"}
            await self._database["deletions"].update_one(
                entry,
                {"$setOnInsert": {"_id": uuid4(), "requested_at": now, "due_at": now}},
                upsert=True,
            )
            waiting = await self._database["deletions"].find_one(entry)
            assert waiting  # noqa: S101 (it was just saved)
            await self._delete(waiting)
        await self._remove("workspaces", {"owner_id": user_id})
        user = await self._database["users"].find_one({"_id": user_id}, {"email": 1})
        whose = [{"user_id": user_id}, *([{"email": user["email"]}] if user else [])]
        for name in ("links", "messages"):
            await self._remove(name, {"$or": whose})
        await self._remove("usage", {"account_id": user_id})
        await self._remove("waiting_owners", {"_id": user_id})
        await self._remove("plan_payments", {"account_id": user_id})
        await self._remove("checkouts", {"account_id": user_id})
        # The months first, so that no timer can open one in between and make purses again.
        for name in ("credit_months", "credit_payments", "credit_checkouts", "credit_changes"):
            await self._remove(name, {"account_id": user_id})
        await self._remove("credits", {"_id": user_id})
        await self._remove("sessions", {"user_id": user_id})
        # In stores of others, what they did stays, without their address.
        await self._database["helpers"].update_many(
            {"$or": whose},
            {
                "$set": {"state": "removed"},
                "$unset": {"email": "", "token_hash": "", "expires_at": ""},
            },
        )
        await self._remove("users", {"_id": user_id})

    async def _delete_store(self, store_id: UUID) -> None:
        """The store's own record goes last, so that a repeat finds it."""
        store = await self._database["stores"].find_one({"_id": store_id})
        jobs = await self._database["jobs"].find({"store_id": store_id}, {"_id": 1}).to_list()
        threads = {"thread_id": {"$in": [str(job["_id"]) for job in jobs]}}
        for name in ("checkpoints", "checkpoint_writes"):
            await self._remove(name, threads)
        for name in sorted(STORE_COLLECTIONS):
            await self._remove(name, {"store_id": store_id})
        await self._remove("reports", {"on_store": store_id})
        await self._remove("reviews", {"on_store": store_id})
        if store:
            await self._remove("workspaces", {"_id": store["workspace_id"]})
            await self._remove("stores", {"_id": store_id})

    async def _remove(self, name: str, query: Mapping[str, Any]) -> None:
        await self._database[name].delete_many(query)

    async def was_restored(self) -> bool:
        return await self._database["server"].find_one({"_id": "restored"}) is not None

    async def clean_restored(self) -> None:
        """After restoring a backup: deletes again, closes again, and signs everybody out."""
        for name in ("sessions", "links", "messages"):
            await self._remove(name, {})
        for entry in await self._database["deletions"].find({"state": "finished"}).to_list():
            await self._delete_again(entry)

        async def settle(store: Record) -> None:
            await _together(self._database, lambda session: self._settle(store, session))

        for store in await self._database["stores"].find().to_list():
            await settle(store)
        await self._remove("server", {"_id": "restored"})


def _without(part: str, fields: Record) -> Record:
    """Changes a part of an order only where it is there. Tests have none of them."""
    return {
        "$cond": [
            {"$eq": [{"$type": f"${part}"}, "object"]},
            {"$mergeObjects": [f"${part}", fields]},
            "$$REMOVE",
        ]
    }


def _each_without(part: str, fields: Record) -> Record:
    emptied = {"$mergeObjects": ["$$one", fields]}
    return {
        "$cond": [
            {"$isArray": f"${part}"},
            {"$map": {"input": f"${part}", "as": "one", "in": emptied}},
            "$$REMOVE",
        ]
    }


_REAL = {"$eq": ["$is_test", False]}
# An order without its shopper: every field and every free text that could name a person.
_NO_SHOPPER: list[Record] = [
    {
        "$set": {
            "customer_name": None,
            "customer_email": None,
            "details_until": None,
            "customer_phone": {"$cond": [_REAL, None, "$$REMOVE"]},
            "customer_address": {"$cond": [_REAL, None, "$$REMOVE"]},
            "payment": _without(
                "payment",
                {
                    "reference": None,
                    "returned_note": {
                        "$cond": [{"$gt": ["$payment.returned_note", None]}, "", "$$REMOVE"]
                    },
                },
            ),
            "steps": _each_without("steps", {"note": ""}),
            "requests": _each_without("requests", {"text": "", "reply": ""}),
            "answer": _without("answer", {"text": ""}),
        }
    }
]


class RetentionData:
    """Deletes personal details that are too old, in all stores. Used only by the worker."""

    def __init__(self, database: Database) -> None:
        self._database = database

    @property
    def costs(self) -> "CostData":
        return CostData(self._database)

    async def settle_finished(self) -> int:
        """Gives back what finished jobs still hold, if a program stopped just before."""
        query = {"settled": False, "status": {"$in": _OVER}}
        found = await self._database["jobs"].find(query).limit(500).to_list()
        for job in found:
            await UsageData(self._database).settle(job)
        return len(found)

    @property
    def rules(self) -> RuleData:
        return RuleData(self._database)

    async def unpaid(self, now: datetime) -> list[tuple[StoreData, UUID]]:
        """Orders whose time to pay is over, the oldest first."""
        due = self._database["orders"].find({"pay_until": {"$lte": now}}, {"store_id": 1})
        found = await due.sort("pay_until", 1).limit(500).to_list()
        return [(StoreData(self._database, one["store_id"]), one["_id"]) for one in found]

    async def drop_order_messages(self) -> None:
        kinds = {"$in": ["order_step", "new_order", "new_orders"]}
        await self._database["messages"].delete_many({"kind": kinds})

    async def forget_shoppers(self, now: datetime) -> int:
        """Removes the shopper's details from old orders. Returns how many it changed."""
        old = {"details_until": {"$lte": now}}
        # First the photos, so that none is left if this stops in the middle.
        shown = {**old, "requests.photos": {"$gte": 1}}
        ids = await self._database["orders"].distinct("_id", shown)
        if ids:
            await self._database["request_photos"].delete_many({"order_id": {"$in": ids}})
        changed = await self._database["orders"].update_many(old, _NO_SHOPPER)
        # Who wrote a report is needed only for an answer.
        await self._database["reports"].update_many(
            {"created_at": {"$lte": now - timedelta(days=30)}}, {"$unset": {"email": 1}}
        )
        return changed.modified_count


class JobQueueData:
    """Finds the next job for a worker, before its store is known. Used only by the worker."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def take_next(
        self,
        query: Mapping[str, Any],
        update: Mapping[str, Any],
        make_event: Callable[[Record], Record],
    ) -> tuple[StoreData, Record] | None:
        """Changes the oldest matching job, and returns it with access to its store only."""
        jobs = self._database["jobs"]
        # Most checks find nothing, so look before starting a transaction.
        if await jobs.find_one(query, {"_id": 1}) is None:
            return None

        async def work(session: AsyncClientSession) -> Record | None:
            job = await jobs.find_one_and_update(
                query,
                update,
                sort=[("created_at", 1), ("_id", 1)],
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if job is not None:
                await self._database["events"].insert_one(
                    {**make_event(job), "store_id": job["store_id"]}, session=session
                )
            return job

        job = await _together(self._database, work)
        return None if job is None else (StoreData(self._database, job["store_id"]), job)
