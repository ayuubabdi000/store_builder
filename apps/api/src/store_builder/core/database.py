"""The only application module that may use the MongoDB driver.

Store-owned records are reachable only through StoreData, which is opened for one store.
The few reads that happen before a store is known are narrow functions on AccountData.
"""

from collections.abc import Awaitable, Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pymongo import AsyncMongoClient, MongoClient, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import BulkWriteError, ConnectionFailure, DuplicateKeyError

Record = dict[str, Any]
Client = AsyncMongoClient[Record]
Database = AsyncDatabase[Record]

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
class StoreChange:
    """A change to the store's own record. Nothing is saved unless the store is as in `when`."""

    fields: Mapping[str, Any]
    when: Mapping[str, Any] = field(default_factory=dict)


Part = Insert | Change | StoreChange
# Everything else about a store is decided when it is created.
_STORE_FIELDS = frozenset(
    {"status", "current_version_id", "live_deployment_id", "public_access", "testing_until"}
)


class StoreData:
    """Reads and writes the records of exactly one store."""

    def __init__(self, database: Database, store_id: UUID) -> None:
        if not isinstance(store_id, UUID):
            raise UnsafeQuery("A store is required.")
        self._database = database
        self._store_id = store_id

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

        async def work(session: AsyncClientSession) -> None:
            for part in parts:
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
                if isinstance(part, Change):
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
]


_HOSTED = ("building", "status_unknown", "verifying", "live")


class AccountData:
    """Accounts, sessions, and finding a user's own workspaces, before any store is known."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def version_exists(self, version_id: UUID) -> bool:
        """Whether a preview address belongs to a real store. Says nothing about whose it is."""
        for name in ("store_versions", "change_requests"):  # a change has a preview of its own
            if await self._database[name].find_one({"_id": version_id}, {"_id": 1}):
                return True
        return False

    async def create_user(self, user: Record) -> None:
        try:
            await self._database["users"].insert_one(user)
        except DuplicateKeyError as exc:
            raise DuplicateRecord("users") from exc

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
        return await self._database["users"].find_one(
            {"_id": session["user_id"]}, {"password_hash": 0}
        )

    async def delete_session(self, token_hash: bytes) -> None:
        await self._database["sessions"].delete_one({"token_hash": token_hash})

    async def create_workspace(self, workspace: Record, store: Record, brief: Record) -> None:
        """Saves all three or none, so a workspace always has its store and brief."""
        async with self._database.client.start_session() as session:
            async with await session.start_transaction():
                await self._database["workspaces"].insert_one(workspace, session=session)
                await self._database["stores"].insert_one(store, session=session)
                await self._database["briefs"].insert_one(brief, session=session)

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

    async def find_workspace(self, workspace_id: UUID, owner_id: UUID) -> Record | None:
        """The workspace with its store, only if this user owns it."""
        cursor = await self._database["workspaces"].aggregate(
            [{"$match": {"_id": workspace_id, "owner_id": owner_id}}, *_WITH_STORE]
        )
        found = await cursor.to_list()
        return found[0] if found else None

    def open_store(self, workspace: Record) -> StoreData:
        """Takes a record from find_workspace, which has already checked the owner."""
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
        is_open = [{"public_access": True}, {"testing_until": {"$gt": datetime.now(UTC)}}]
        store = await self._database["stores"].find_one({"public_id": public_id, "$or": is_open})
        return StoreData(self._database, store["_id"]) if store else None


@dataclass(frozen=True)
class Hosted:
    """One version that should be running on this server."""

    deployment_id: UUID
    version_id: UUID
    public_id: str
    live: bool  # shoppers see it. Otherwise it is being tested.
    store: StoreData


class HostedData:
    """Stores that are published on this server, across all owners. Used only to show them."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def wanted(self) -> list[Hosted]:
        """Every published version, and those being tested by a job that is not over."""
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
                            "pipeline": [{"$project": {"status": 1, "public_id": 1}}],
                            "as": field,
                        }
                    }
                    for name, field in (("jobs", "job_id"), ("stores", "store_id"))
                ),
            ]
        )
        return [
            Hosted(
                one["_id"],
                one["version_id"],
                store["public_id"],
                one["status"] == "live",
                StoreData(self._database, store["_id"]),
            )
            for one in await cursor.to_list()
            for store in one["store_id"]
            if one["status"] == "live"
            or not any(job["status"] in ("failed", "cancelled") for job in one["job_id"])
        ]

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

    async def open_shop(self, name: str) -> StoreData | None:
        """The store at an address where shoppers can order. Only a published one."""
        query = {"public_name": name, "public_access": True, "status": "live"}
        store = await self._database["stores"].find_one(query, {"_id": 1})
        return StoreData(self._database, store["_id"]) if store else None

    async def show(self, deployment_id: UUID, name: str) -> bool:
        """Moves a store's address to this version. Raises DuplicateRecord if it is another's."""
        found = await self._database["deployments"].find_one({"_id": deployment_id})
        if found is None:
            return False
        shown = {"public_name": name, "shown_deployment_id": deployment_id}
        try:
            changed = await self._database["stores"].update_one(
                {"_id": found["store_id"]}, {"$set": shown}
            )
        except DuplicateKeyError as exc:
            raise DuplicateRecord("stores") from exc
        return changed.matched_count == 1

    async def count_others(self, store_id: UUID) -> int:
        """How many other stores are published."""
        return await self._database["deployments"].count_documents(
            {"status": "live", "provider": "server", "store_id": {"$ne": store_id}}
        )


class RetentionData:
    """Deletes personal details that are too old, in all stores. Used only by the worker."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def forget_shoppers(self, now: datetime) -> int:
        """Removes the name and email address from old orders. Returns how many it changed."""
        nothing = {"customer_name": None, "customer_email": None, "details_until": None}
        changed = await self._database["orders"].update_many(
            {"details_until": {"$lte": now}}, {"$set": nothing}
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
