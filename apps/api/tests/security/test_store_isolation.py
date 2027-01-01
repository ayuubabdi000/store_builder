"""Two stores must never see each other's records (NFR-003)."""

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from pymongo.errors import OperationFailure, WriteError

from store_builder.core.database import (
    STORE_COLLECTIONS,
    Database,
    DuplicateRecord,
    StoreData,
    UnsafeQuery,
)

SOURCE = Path(__file__).resolve().parents[2] / "src" / "store_builder"
NOW = datetime.now(UTC)
LATER = NOW + timedelta(days=1)
# One valid example of every store-owned record. A new collection must be added here.
EXAMPLES = {
    "briefs": {"updated_at": NOW, "description": "secret plan"},
    "brand_profiles": {
        "revision": 1,
        "status": "draft",
        "name": "Shop",
        "tagline": "Line",
        "description": "Text",
        "tone": {},
        "colors": {},
        "font": "Inter",
        "created_at": NOW,
    },
    "products": {
        "slug": "hat",
        "name": "Hat",
        "description": "Text",
        "price_minor": 100,
        "currency": "USD",
        "category": "Hats",
        "image": {},
        "availability": "available",
        "status": "draft",
        "source": "manual",
        "position": 1,
        "created_at": NOW,
    },
    "product_sources": {
        "product_id": uuid4(),
        "marketplace": "1688",
        "provider": "apish",
        "listing_id": "1",
        "cost_minor": 100,
        "cost_currency": "USD",
        "found_at": NOW,
        "created_at": NOW,
    },
    "sourcing": {"revision": 1, "updated_at": NOW, "kilo_minor": 800, "kilo_currency": "USD"},
    "product_costs": {
        "product_id": uuid4(),
        "updated_at": NOW,
        "own_minor": 73_913,
        "own_currency": "USD",
    },
    "source_changes": {"product_id": uuid4(), "at": NOW, "what": "gone", "open": True},
    "photo_drafts": {
        "position": 1,
        "photos": [uuid4()],
        "name": "Red dress",
        "revision": 1,
        "created_at": NOW,
        "updated_at": NOW,
    },
    "mail_choices": {
        "user_id": uuid4(),
        "orders": True,
        "stock": True,
        "week": False,
        "stop_key": "k" * 32,
    },
    "readers": {
        "email": "reader@example.com",
        "state": "reads",
        "asked_at": NOW,
        "agreed_at": NOW,
        "words": "1/en",
        "stop_key": "r" * 32,
    },
    "newsletters": {
        "subject": "New dresses",
        "text": "They are here.",
        "state": "draft",
        "created_at": NOW,
        "updated_at": NOW,
    },
    "product_candidates": {
        "job_id": uuid4(),
        "marketplace": "1688",
        "listing_id": "1",
        "details": {},
        "expires_at": LATER,
        "created_at": NOW,
    },
    "search_photos": {"job_id": uuid4(), "data": b"x", "expires_at": LATER, "created_at": NOW},
    "store_images": {
        "job_id": uuid4(),
        "kind": "hero",
        "product_id": None,
        "status": "draft",
        "current": False,
        "alt": "Hat",
        "width": 10,
        "height": 10,
        "source_image_id": None,
        "from_supplier": False,
        "is_example": True,
        "data": b"x",
        "created_at": NOW,
    },
    "store_configs": {
        "job_id": None,
        "revision": 1,
        "schema_version": 1,
        "settings": {},
        "created_at": NOW,
    },
    "store_versions": {
        "job_id": None,
        "number": 1,
        "storefront_commit": "abcdef0",
        "config_id": uuid4(),
        "patch": "",
        "catalog_snapshot": [],
        "checksum": "0" * 64,
        "created_at": NOW,
    },
    "change_requests": {
        "job_id": uuid4(),
        "base_version_id": uuid4(),
        "request": "Make the header compact",
        "status": "ready",
        "summary": "The header is compact.",
        "notes": [],
        "design": {},
        "check_results": [],
        "diff": "",
        "storefront_commit": "0" * 40,
        "config_id": uuid4(),
        "patch": "",
        "checksum": "0" * 64,
        "created_at": NOW,
        "decided_at": None,
    },
    "deployments": {
        "job_id": uuid4(),
        "version_id": uuid4(),
        "approval_id": uuid4(),
        "status": "queued",
        "provider": "fake",
        "provider_id": None,
        "url": None,
        "error_code": None,
        "created_at": NOW,
        "finished_at": None,
    },
    "approvals": {
        "user_id": uuid4(),
        "subject_type": "brand",
        "subject_id": uuid4(),
        "decision": "approved",
        "created_at": NOW,
    },
    "carts": {
        "token_hash": b"x" * 32,
        "status": "open",
        "revision": 1,
        "items": [{"product_id": uuid4(), "variant_id": None, "quantity": 1}],
        "created_at": NOW,
        "expires_at": LATER,
    },
    "orders": {
        "cart_id": uuid4(),
        "number": 1,
        "is_test": True,
        "customer_name": "Asha",
        "customer_email": "asha@example.com",
        "details_until": LATER,
        "currency": "USD",
        "items": [
            {
                "product_id": uuid4(),
                "variant_id": None,
                "product_name": "Hat",
                "variant_label": "",
                "unit_price_minor": 100,
                "quantity": 2,
                "line_total_minor": 200,
            }
        ],
        "total_minor": 200,
        "created_at": NOW,
    },
    "codes": {
        "word": "EID10",
        "kind": "percent",
        "value": 10,
        "begins": NOW,
        "ends": LATER,
        "smallest_minor": 0,
        "most_uses": None,
        "once_each": True,
        "on": True,
        "used": 0,
        "revision": 1,
        "created_at": NOW,
    },
    "product_reviews": {
        "product_id": uuid4(),
        "order_id": uuid4(),
        "stars": 4,
        "text": "Fine",
        "language": "en",
        "state": "shown",
        "at": NOW,
    },
    "request_photos": {
        "order_id": uuid4(),
        "request_id": uuid4(),
        "data": b"photo",
        "at": NOW,
    },
    "helpers": {
        "email": "helper@example.com",
        "orders": True,
        "products": False,
        "state": "works",
        "invited_at": NOW,
    },
    "visit_days": {"day": "2027-01-05", "visitors": 3, "delete_at": LATER},
    "store_loads": {"minute": NOW, "at": NOW, "pages": 3, "kept": 2, "made_ms": 90},
    "server_requests": {"state": "asked", "created_at": NOW, "updated_at": NOW},
    "receipts": {
        "number": 1,
        "kind": "paid",
        "order_id": uuid4(),
        "order_number": 1,
        "currency": "USD",
        "seller": {"name": "Asha", "address": "", "number": ""},
        "lines": [],
        "discount_minor": 0,
        "delivery_minor": 0,
        "total_minor": 0,
        "taxes": [],
        "paid_with": "",
        "at": NOW,
    },
    "code_uses": {
        "code_id": uuid4(),
        "order_id": uuid4(),
        "phone": b"p" * 32,
        "until": LATER,
    },
    "stock": {"product_id": uuid4(), "variant_id": None, "quantity": 5, "updated_at": NOW},
    "selling": {
        "methods": [
            {
                "id": uuid4(),
                "kind": "mobile",
                "service": "EVC Plus",
                "number": "0612345678",
                "name": "Asha",
                "on": True,
            },
            {"id": uuid4(), "kind": "cash", "highest_minor": 5_000, "on": False},
        ],
        "areas": [{"id": uuid4(), "name": "Hodan", "price_minor": 150, "time": "1 day"}],
        "collect": {"on": True, "place": "Bakara market", "time": "9 to 17"},
        "returns": "Send it back within 14 days.",
        "return_days": 14,
        "pay_hours": 48,
        "revision": 1,
        "updated_at": NOW,
    },
    "image_sizes": {"image_id": uuid4(), "width": 400, "data": b"x", "created_at": NOW},
    "jobs": {"kind": "generate", "status": "queued", "attempts": 0, "created_at": NOW},
    "events": {"type": "job.queued", "created_at": NOW},
}


def test_every_store_collection_has_an_example() -> None:
    assert set(EXAMPLES) == STORE_COLLECTIONS


@pytest.mark.parametrize("name", sorted(STORE_COLLECTIONS))
async def test_other_store_cannot_reach_a_record(app_db: Database, name: str) -> None:
    mine, other = StoreData(app_db, uuid4()), StoreData(app_db, uuid4())
    record_id = uuid4()
    await mine.insert(name, {"_id": record_id, **EXAMPLES[name]})
    by_id = {"_id": record_id}
    attempts = [
        by_id,
        {**by_id, "store_id": mine.store_id},
        {"$or": [{"store_id": mine.store_id}, by_id]},
    ]
    for query in attempts:
        assert await other.find_one(name, query) is None
        assert await other.find(name, query) == []
        assert await other.update_one(name, query, {"$set": {"created_at": NOW}}) is None
        assert await other.delete(name, query) == 0
    assert await other.aggregate(name, [{"$match": by_id}]) == []

    found = await mine.find_one(name, by_id)
    assert found and found["store_id"] == mine.store_id


async def test_records_cannot_change_store(app_db: Database) -> None:
    mine, other = StoreData(app_db, uuid4()), uuid4()
    with pytest.raises(UnsafeQuery):
        await mine.insert("briefs", {"_id": uuid4(), "store_id": other, **EXAMPLES["briefs"]})
    for update in ({"$set": {"store_id": other}}, {"$rename": {"_x": "store_id"}}, {}, {"a": 1}):
        with pytest.raises(UnsafeQuery):
            await mine.update_one("briefs", {}, update)


@pytest.mark.parametrize(
    "stage",
    [
        {"$lookup": {"from": "briefs", "pipeline": [], "as": "x"}},
        {"$unionWith": "briefs"},
        {"$facet": {"x": [{"$lookup": {"from": "briefs", "pipeline": [], "as": "x"}}]}},
        {"$merge": "briefs"},
    ],
)
async def test_aggregations_cannot_leave_the_store(app_db: Database, stage: dict) -> None:
    with pytest.raises(UnsafeQuery):
        await StoreData(app_db, uuid4()).aggregate("jobs", [stage])


async def test_a_store_is_required_and_other_collections_are_refused(app_db: Database) -> None:
    with pytest.raises(UnsafeQuery):
        StoreData(app_db, None)  # type: ignore[arg-type]
    for name in ("users", "sessions", "stores", "unknown"):
        with pytest.raises(UnsafeQuery):
            await StoreData(app_db, uuid4()).find(name, {})


async def test_one_unfinished_job_per_store(app_db: Database) -> None:
    store = StoreData(app_db, uuid4())
    await store.insert("jobs", {"_id": uuid4(), **EXAMPLES["jobs"], "status": "succeeded"})
    await store.insert("jobs", {"_id": uuid4(), **EXAMPLES["jobs"]})
    with pytest.raises(DuplicateRecord):
        await store.insert("jobs", {"_id": uuid4(), **EXAMPLES["jobs"]})
    await StoreData(app_db, uuid4()).insert("jobs", {"_id": uuid4(), **EXAMPLES["jobs"]})


async def test_database_rules_cover_every_collection(admin_db: Database) -> None:
    for info in await (await admin_db.list_collections()).to_list():
        name = info["name"]
        if name == "migrations" or name.startswith("system."):
            continue
        schema = info["options"]["validator"]["$jsonSchema"]
        owned = "store_id" in schema["properties"]
        assert owned == (name in STORE_COLLECTIONS), f"{name} is not registered as store-owned"
        if owned:
            assert "store_id" in schema["required"]
            indexes = await admin_db[name].index_information()
            assert any(index["key"][0][0] == "store_id" for index in indexes.values())


@pytest.mark.parametrize("name", sorted(STORE_COLLECTIONS))
async def test_database_refuses_a_record_without_a_store(app_db: Database, name: str) -> None:
    with pytest.raises(WriteError):
        await app_db[name].insert_one({"_id": uuid4(), **EXAMPLES[name]})


async def test_application_cannot_change_the_structure(app_db: Database) -> None:
    attempts = [
        app_db.create_collection("extra"),
        app_db.drop_collection("jobs"),
        app_db.command("collMod", "jobs", validator={}),
        app_db["jobs"].create_index("kind"),
        app_db["jobs"].drop_index("one_unfinished_job"),
    ]
    for attempt in attempts:
        with pytest.raises(OperationFailure) as refused:
            await attempt
        assert refused.value.code == 13  # not authorized


def test_only_the_data_layer_uses_the_driver() -> None:
    offenders = []
    for path in SOURCE.rglob("*.py"):
        if path == SOURCE / "core" / "database.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            names = (
                [alias.name for alias in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            if any(name.split(".")[0] in ("pymongo", "motor", "bson") for name in names):
                offenders.append(str(path.relative_to(SOURCE)))
    assert offenders == []
