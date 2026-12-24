"""A version is rebuilt exactly, or refused (NFR-008)."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from store_builder.commerce import versions
from store_builder.commerce.versions import (
    CONFIG_FILE,
    VersionError,
    build_source,
    checksum,
    latest_commit,
    rebuild,
    version_record,
)
from store_builder.core.database import Database, StoreData

SETTINGS = {"schema_version": 1, "brand": {"name": "Café 蜂"}}


def new_file(path: str, text: str = "a { color: red; }") -> str:
    return f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+{text}\n"


async def test_the_same_parts_give_the_same_source() -> None:
    commit = await latest_commit()
    first = await build_source(commit, SETTINGS)
    again = await build_source(commit, dict(reversed(SETTINGS.items())))  # the order is no matter
    assert checksum(first) == checksum(again)
    assert "Café 蜂" in first[CONFIG_FILE].decode()
    assert "src/app/page.tsx" in first and not any("node_modules" in path for path in first)
    assert b"\r\n" not in first["src/app/page.tsx"]  # the same on every computer
    other = await build_source(commit, {**SETTINGS, "schema_version": 2})
    assert checksum(first) != checksum(other)


def test_the_checksum_covers_names_and_contents() -> None:
    files = [{"a": b"1", "b": b"2"}, {"a": b"2", "b": b"1"}, {"a": b"1b", "": b"2"}, {"a": b"12"}]
    assert len({checksum(one) for one in files}) == len(files)


async def test_a_patch_changes_only_the_look() -> None:
    commit = await latest_commit()
    plain = await build_source(commit, SETTINGS)
    changed = await build_source(commit, SETTINGS, new_file("src/styles/extra.css"))
    assert changed.keys() - plain.keys() == {"src/styles/extra.css"}
    assert {path: changed[path] for path in plain} == plain


@pytest.mark.parametrize(
    "patch",
    [
        new_file("src/lib/extra.ts"),
        new_file("src/app/extra.tsx"),
        new_file("src/styles/extra.js"),
        new_file("../outside.css"),
        new_file("src/styles/../../next.config.css"),
        "--- a/package.json\n+++ /dev/null\n@@ -1 +0,0 @@\n-{\n",
        f"--- a/{CONFIG_FILE}\n+++ b/{CONFIG_FILE}\n@@ -1,1 +1,2 @@\n {{\n+ \n",
        "diff --git a/src/styles/x.css b/src/styles/x.css\nnew file mode 120000\n"
        "--- /dev/null\n+++ b/src/styles/x.css\n@@ -0,0 +1 @@\n+/etc/passwd\n"
        "\\ No newline at end of file\n",
        "not a patch",
    ],
)
async def test_other_changes_are_refused(patch: str) -> None:
    with pytest.raises(VersionError):
        await build_source(await latest_commit(), SETTINGS, patch)


@pytest.mark.parametrize("commit", ["HEAD", "--output=x", "0" * 40])
async def test_only_a_real_commit_is_used(commit: str) -> None:
    with pytest.raises(VersionError):
        await build_source(commit, SETTINGS)


async def test_a_saved_version_is_rebuilt_or_refused(app_db: Database) -> None:
    store, other = StoreData(app_db, uuid4()), StoreData(app_db, uuid4())
    commit, config_id, version_id = await latest_commit(), uuid4(), uuid4()
    files = await build_source(commit, SETTINGS)
    product = {
        "_id": uuid4(),
        "slug": "cup",
        "name": "Cup",
        "description": "A cup.",
        "price_minor": 900,
        "currency": "USD",
        "category": "Cups",
        "availability": "available",
        "image": {"kind": "placeholder", "ref": "general", "alt": "Cup"},
        "supplier_name": "Private",
    }
    record = version_record(version_id, 1, commit, config_id, "", files, [product], None)
    config = {"_id": config_id, "revision": 1, "schema_version": 1, "settings": SETTINGS}
    await store.insert("store_configs", {**config, "job_id": None, "created_at": datetime.now(UTC)})
    await store.insert("store_versions", record)
    assert "Private" not in str(record["catalog_snapshot"])
    assert await rebuild(store, version_id) == files
    with pytest.raises(VersionError):
        await rebuild(other, version_id)
    changed = {"$set": {"settings": {**SETTINGS, "schema_version": 2}}}
    await store.update_one("store_configs", {"_id": config_id}, changed)
    with pytest.raises(VersionError, match="different"):
        await rebuild(store, version_id)


async def test_a_kept_storefront_can_be_rebuilt_without_its_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new copy of the server knows only the newest storefront."""
    monkeypatch.setenv("STOREFRONT_ARCHIVE", str(tmp_path / "kept"))
    (tmp_path / "kept").mkdir()
    commit = await latest_commit()
    before = checksum(await build_source(commit, SETTINGS))
    monkeypatch.setattr(versions, "REPOSITORY", tmp_path)
    assert checksum(await build_source(commit, SETTINGS)) == before
    assert [file.name for file in (tmp_path / "kept").iterdir()] == [f"{commit}.tar"]
    with pytest.raises(VersionError):
        await build_source("0" * 40, SETTINGS)
