"""A store's own web address: the proof, and looking again (006, FR-520, FR-521).

The proof is a line that only the owner of the address can write (a TXT record), with a code of
this store. Leading to our server alone proves nothing, because then anybody could claim the
address for another store.
"""

import asyncio
import logging
import re
import secrets
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

import dns.asyncresolver
import dns.exception
import dns.resolver

from store_builder.core.config import Settings
from store_builder.core.database import DomainData, Record

logger = logging.getLogger(__name__)
Problem = Literal["no_proof", "leads_elsewhere", "leads_nowhere"]
LABEL = "_store-builder"
PART = r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?"
ADDRESS = re.compile(rf"({PART}\.)+[a-z][a-z0-9-]{{0,61}}[a-z0-9]")
PAUSE = 60 * 60.0  # seconds between looks at all of them
PATIENCE = timedelta(days=1)  # until an address that leads elsewhere is given up


class Unclear(Exception):
    """Nobody answered. That says nothing about the address, so nothing changes."""


class Names(Protocol):
    async def texts(self, name: str) -> list[str]: ...
    async def places(self, name: str) -> set[str]: ...


class RealNames:
    """Asks the name service of the internet."""

    def __init__(self) -> None:
        self._resolver: dns.asyncresolver.Resolver | None = None

    async def _ask(self, name: str, kind: str) -> list[Any]:
        try:
            if self._resolver is None:
                self._resolver = dns.asyncresolver.Resolver()
                self._resolver.lifetime = 8.0
            return list(await self._resolver.resolve(name, kind))
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return []
        except dns.exception.DNSException as problem:
            raise Unclear(str(problem)) from None

    async def texts(self, name: str) -> list[str]:
        found = await self._ask(name, "TXT")
        return [b"".join(one.strings).decode(errors="replace") for one in found]

    async def places(self, name: str) -> set[str]:
        four, six = await asyncio.gather(self._ask(name, "A"), self._ask(name, "AAAA"))
        return {one.address for one in (*four, *six)}


def clean_address(typed: str) -> str | None:
    """`https://www.Honeywick.com/shop` is honeywick.com. None if it cannot be an address."""
    text = typed.strip().lower()
    text = urlsplit(text if "://" in text else f"https://{text}").hostname or ""
    try:
        text = text.encode("idna").decode()
    except UnicodeError:
        return None
    text = text.removeprefix("www.")
    return text if len(text) <= 253 and ADDRESS.fullmatch(text) else None


def is_ours(settings: Settings, address: str) -> bool:
    """Nobody can take an address of Store Builder itself."""
    ours = {
        urlsplit(one).hostname or ""
        for one in (settings.workspace_origin, settings.preview_origin, settings.shops_origin)
    }
    return any(
        address == one or address.endswith(f".{one}") or one.endswith(f".{address}") for one in ours
    )


def new_domain(address: str) -> Record:
    return {
        "address": address,
        "token": f"store-builder={secrets.token_hex(16)}",
        "state": "waiting",
    }


async def server_places(settings: Settings, names: Names) -> set[str]:
    """Where all stores are. Every name below the address for stores leads there."""
    return await names.places(f"look.{urlsplit(settings.shops_origin).hostname}")


@dataclass(frozen=True)
class Look:
    problem: Problem | None


async def look_at(names: Names, domain: Record, server: Iterable[str]) -> Look:
    """What is missing. The proof is needed once, and the right way always."""
    if "proven_at" not in domain:
        if domain["token"] not in await names.texts(f"{LABEL}.{domain['address']}"):
            return Look("no_proof")
    places = await names.places(domain["address"])
    if not places:
        return Look("leads_nowhere")
    # One wrong way of several would lead some visitors elsewhere.
    return Look(None if places <= set(server) else "leads_elsewhere")


def after(domain: Record, look: Look, now: datetime) -> Record:
    """The domain as it is from now on."""
    new = {k: v for k, v in domain.items() if k not in ("problem", "wrong_since")}
    new["looked_at"] = now
    if look.problem != "no_proof":
        new.setdefault("proven_at", now)
    if look.problem is None:
        return {**new, "state": "works"}
    new["problem"] = look.problem
    if domain["state"] == "works":
        since = domain.get("wrong_since", now)
        if now - since >= PATIENCE:
            return {**new, "state": "lost"}
        new["wrong_since"] = since
    return new


async def look_again(data: DomainData, settings: Settings, names: Names) -> None:
    """All stores with an own address, one after the other."""
    now = datetime.now(UTC)
    found = await data.to_look_at()
    if not found:
        return
    server = await server_places(settings, names)
    if not server:
        return  # our own name service does not answer, so nothing can be said about others
    for store_id, domain in found:
        try:
            new = after(domain, await look_at(names, domain, server), now)
        except Unclear:
            continue
        await data.save(store_id, domain, new)
        if domain["state"] != new["state"]:
            logger.info("own address", extra={"store_id": store_id, "reason": new["state"]})
            if new["state"] == "lost" and settings.mail_provider != "off":
                await data.tell_owner(store_id, "domain_lost")


async def keep_looking(data: DomainData, settings: Settings, names: Names) -> None:
    """Runs in the worker until it is cancelled."""
    while True:
        try:
            await look_again(data, settings, names)
        except Exception:  # tried again an hour later
            logger.exception("could not look at own addresses")
        await asyncio.sleep(PAUSE)
