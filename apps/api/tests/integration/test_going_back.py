"""The version before must still work with the newer database (006, FR-531)."""

import ast
import importlib
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from store_builder.core.database import Database, connect
from tests.conftest import ADMIN_URI
from tests.narrower import narrower
from tests.shop import NAME

FOLDER = Path(__file__).resolve().parents[2] / "migrations"
ALL = sorted(path.stem for path in FOLDER.glob("[0-9]*.py"))
# Nobody goes back to a version before this one, because that was before going back existed.
NEW = [name for name in ALL if name > "0034_plans"]
REMOVES = {
    "drop", "drop_collection", "drop_database", "drop_index", "drop_indexes", "rename",
    "delete_one", "delete_many", "find_one_and_delete", "$unset", "$rename", "$pull", "dropIndexes",
}  # fmt: skip
SAYS = (
    "The version before could not work with this. Add something new, and remove the old one later."
)


def removes(source: str) -> set[str]:
    words = {node.attr for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Attribute)}
    words |= {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    return words & REMOVES


def once_only(old: dict[str, Any], before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """New rules that a value may be there only once. One for records with a field that the version
    before does not know is fine, because that version never writes such a record."""
    known = old.get("properties", {}).keys()
    found = []
    for name in after.keys() - before.keys():
        only_for = after[name].get("partialFilterExpression", {})
        if not any(rule == {"$exists": True} and f not in known for f, rule in only_for.items()):
            found.append(f"allows only once: {name}")
    return sorted(found)


def test_a_value_that_may_be_there_only_once() -> None:
    old = {"properties": {"number": {}}}
    new = {"partialFilterExpression": {"checkout": {"$exists": True}}}
    assert once_only(old, {}, {"x": new}) == []
    assert once_only(old, {"x": {}}, {"x": {}}) == []
    for wrong in (
        {},
        {"partialFilterExpression": {"number": {"$exists": True}}},
        {"partialFilterExpression": {"checkout": {"$gt": 1}}},
        {"partialFilterExpression": {"number": 5}},
    ):
        assert once_only(old, {}, {"x": wrong}) == ["allows only once: x"]


def test_what_removes_something_is_found() -> None:
    assert removes('await database["a"].drop_index("x")') == {"drop_index"}
    assert removes('update_many({}, {"$rename": {"a": "b"}})') == {"$rename"}
    assert removes('"""Never use a drop here."""\ncreate_index("x")') == set()


@pytest.mark.parametrize("name", NEW)
def test_a_new_migration_removes_nothing(name: str) -> None:
    assert removes((FOLDER / f"{name}.py").read_text("utf-8")) == set(), SAYS


@pytest.fixture
async def fresh() -> AsyncIterator[Database]:
    """The user for tests may only change this one database, so it is made anew."""
    client = connect(ADMIN_URI)
    await client.drop_database(NAME)
    yield client[NAME]
    await client.close()


async def rules(database: Database) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """The rules of each collection, and which of its indexes allow a value only once."""
    schemas, once = {}, {}
    for name in await database.list_collection_names():
        options = await database[name].options()
        schemas[name] = options.get("validator", {}).get("$jsonSchema", {})
        indexes = await database[name].index_information()
        once[name] = {index: about for index, about in indexes.items() if about.get("unique")}
    return schemas, once


async def test_new_rules_only_allow_more(fresh: Database) -> None:
    """Also makes the whole database again, one step after the other."""
    before: tuple[dict[str, Any], dict[str, dict[str, Any]]] = ({}, {})
    wrong = []
    for name in ALL:
        await importlib.import_module(f"migrations.{name}").up(fresh)
        await fresh["migrations"].insert_one({"_id": name})
        after = await rules(fresh)
        if name in NEW:
            for collection, old in before[0].items():
                found = narrower(old, after[0].get(collection, {"enum": []}))
                found += once_only(old, before[1][collection], after[1].get(collection, {}))
                wrong += [f"{name}, {collection}, {one}" for one in found]
        before = after
    assert not wrong, f"{SAYS} {wrong}"
