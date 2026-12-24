"""Store versions: everything needed to rebuild a store exactly as it was (NFR-008).

A version is the shared storefront at one commit, the store's settings, and its accepted changes.
"""

import asyncio
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from store_builder.commerce.storefront_routes import public_product
from store_builder.core.database import Record, StoreData

REPOSITORY = Path(__file__).resolve().parents[5]
CONFIG_FILE = "store.config.json"
# The only files that a store's own changes may touch.
EDITABLE = re.compile(r"src/(components|sections|styles)/[\w./-]+\.(tsx|ts|css)")
# Links and programs. Windows would unpack a link as a normal file, so this is checked first.
SPECIAL_FILE = re.compile(r"^(new file mode|new mode|index \S+) (?!100644\s*$)\d+", re.MULTILINE)

Files = dict[str, bytes]  # by path inside storefront/


class VersionError(Exception):
    """This version cannot be built, or is no longer what was recorded."""


def _git(*arguments: str, folder: Path, data: bytes | None = None) -> bytes:
    # Line endings must not depend on the computer, or the checksum would.
    command = ["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", *arguments]
    environment = {**os.environ, "GIT_CEILING_DIRECTORIES": str(folder.parent)}
    done = subprocess.run(  # noqa: S603 (fixed commands without a shell, and a checked commit)
        command, cwd=folder, input=data, capture_output=True, env=environment, timeout=60
    )
    if done.returncode != 0:
        raise VersionError(done.stderr.decode(errors="replace").strip()[:300])
    return done.stdout


def _latest_commit() -> str:
    """The last commit that changed the storefront. Unfinished work is never used."""
    commit = _git("log", "-1", "--format=%H", "--", "storefront", folder=REPOSITORY)
    return commit.decode().strip()


def _packed(commit: str) -> bytes:
    """A server gets each new storefront without the earlier ones, so it keeps every one it used.

    A damaged copy cannot do harm, because a rebuilt version must match its checksum.
    """
    folder = os.environ.get("STOREFRONT_ARCHIVE", "")
    kept = Path(folder) / f"{commit}.tar"
    if folder and kept.is_file():
        return kept.read_bytes()
    packed = _git("archive", "--format=tar", f"{commit}:storefront", folder=REPOSITORY)
    if folder:
        with tempfile.NamedTemporaryFile(dir=folder, suffix=".new", delete=False) as new:
            new.write(packed)
        os.replace(new.name, kept)  # complete at once, or not at all
    return packed


def _read_commit(commit: str) -> Files:
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise VersionError("not a commit")
    packed = _packed(commit)
    files: Files = {}
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        for entry in archive:
            content = archive.extractfile(entry) if entry.isreg() else None
            if content is not None:
                files[entry.name] = content.read()
            elif not entry.isdir():
                raise VersionError(f"{entry.name} is not a normal file")
    return files


def _apply(files: Files, patch: str) -> Files:
    if not patch:
        return files
    if SPECIAL_FILE.search(patch):
        raise VersionError("a store may only have normal files")
    with tempfile.TemporaryDirectory(prefix="store-version-") as name:
        folder = Path(name).resolve()
        for path, content in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(content)
        _git("apply", "--whitespace=nowarn", "-", folder=folder, data=patch.encode())
        changed: Files = {}
        for found in folder.rglob("*"):
            path = found.relative_to(folder).as_posix()
            if found.is_symlink():
                raise VersionError(f"{path} is not a normal file")
            if found.is_file():
                changed[path] = found.read_bytes()
    for path in files.keys() | changed.keys():
        if files.get(path) != changed.get(path) and not EDITABLE.fullmatch(path):
            raise VersionError(f"a store may not change {path}")
    return changed


def _build(commit: str, settings: Record, patch: str) -> Files:
    text = json.dumps(settings, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    # The settings come first, so that a patch can never change them unnoticed.
    return _apply({**_read_commit(commit), CONFIG_FILE: text.encode()}, patch)


def checksum(files: Files) -> str:
    """One value for all names and contents. It changes if anything does."""
    total = hashlib.sha256()
    for path in sorted(files):
        name, content = path.encode(), files[path]
        total.update(b"%d:%s%d:%s" % (len(name), name, len(content), content))
    return total.hexdigest()


async def latest_commit() -> str:
    return await asyncio.to_thread(_latest_commit)


async def source(commit: str) -> Files:
    """The shared storefront as it was at this commit."""
    return await asyncio.to_thread(_read_commit, commit)


async def build_source(commit: str, settings: Record, patch: str = "") -> Files:
    """The complete source of one store. The same three things always give the same files."""
    return await asyncio.to_thread(_build, commit, settings, patch)


def version_record(
    version_id: UUID,
    number: int,
    commit: str,
    config_id: UUID,
    patch: str,
    files: Files,
    products: Sequence[Record],
    job_id: UUID | None,
) -> Record:
    """Saved once and never changed. Shoppers see the live catalog, not this copy of it."""
    return {
        "_id": version_id,
        "number": number,
        "storefront_commit": commit,
        "config_id": config_id,
        "patch": patch,
        "catalog_snapshot": [public_product(product).model_dump() for product in products],
        "checksum": checksum(files),
        "job_id": job_id,
        "created_at": datetime.now(UTC),
    }


async def rebuild(store: StoreData, version_id: UUID) -> Files:
    """The source of a saved version, after confirming that it is still exactly the same."""
    version = await store.find_one("store_versions", {"_id": version_id})
    config = version and await store.find_one("store_configs", {"_id": version["config_id"]})
    if not version or not config:
        raise VersionError("there is no such version")
    files = await build_source(version["storefront_commit"], config["settings"], version["patch"])
    if checksum(files) != version["checksum"]:
        raise VersionError("the rebuilt source is different")
    return files
