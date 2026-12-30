"""Looks at suppliers' prices again, and notices what the owner should know (011, FR-1014 to 1019).

It runs in the worker, because only the worker reaches the marketplace. It never changes a selling
price, a product, or a store: it only writes down what it found, and tells the owner (FR-1017).
"""

import asyncio
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from store_builder.commerce.lowering import asked
from store_builder.core.database import (
    AnswerData,
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    LookData,
    Record,
    Remove,
    StoreData,
)
from store_builder.marketplace.base import (
    Facts,
    Listing,
    ListingGone,
    MarketplaceSearch,
    SearchRefused,
    SearchUnavailable,
)
from store_builder.marketplace.catalog import options_of
from store_builder.sourcing.costs import Numbers, worst
from store_builder.sourcing.losses import numbers_of
from store_builder.sourcing.rates import rates_before

logger = logging.getLogger(__name__)
EVERY = timedelta(days=7)
AGAIN = timedelta(hours=24)  # after the first "not there any more"
OTHER_DAY = timedelta(hours=20)  # at least so far apart are two answers on different days
NO_ANSWER = timedelta(hours=6)
NEVER = datetime(9999, 1, 1, tzinfo=UTC)  # not before the owner wants it
DEARER = 105  # percent of the price that the owner knows
ALIKE = 3  # at least one of so many words of the old title has to be there
OLD_RATES = timedelta(days=7)
AT_ONCE = 5  # products in one round
ROUND = 600.0  # seconds
PAUSE = 3.0  # seconds between two looks at whether an owner is waiting
REST = 86_400.0  # seconds, after the service has refused us


def _words(title: str) -> set[str]:
    """Chinese has no spaces, so there every two neighbors count as a word."""
    found: set[str] = set()
    for word in re.findall(r"\w+", title.casefold()):
        if any(ord(letter) > 0x2E7F for letter in word):
            found |= {word[at : at + 2] for at in range(max(1, len(word) - 1))}
        else:
            found.add(word)
    return found


def same_product(before: str, now: str) -> bool:
    """Suppliers change words all the time. Only a title that is nearly all new is another one."""
    old = _words(before)
    return not old or len(old & _words(now)) * ALIKE >= len(old)


def dearer(source: Record, listing: Listing, versions: list[Record]) -> tuple[int, int] | None:
    """The price that rose most, before and now, if it rose enough."""
    pairs = [(source["cost_minor"], listing.price_minor or 0)]
    for one in source.get("variant_costs", []):
        now = next((v["cost_minor"] for v in versions if v["choices"] == one["choices"]), None)
        if now:
            pairs.append((one["cost_minor"], now))
    before, after = max(pairs, key=lambda pair: pair[1] / pair[0])
    return (before, after) if after * 100 >= before * DEARER else None


@dataclass(frozen=True)
class Found:
    """What a look changes. `changes` are all that hold now, by name, with their details."""

    source: Record  # an update
    changes: Mapping[str, Record] | None = None  # None if this answer says nothing about them


def after_gone(source: Record, now: datetime) -> Found:
    since = source.get("gone_since")
    if since is None:
        return Found({"$set": {"gone_since": now, "look_at": now + AGAIN}})
    if now - since < OTHER_DAY:
        return Found({"$set": {"look_at": since + AGAIN}})
    return Found({"$set": {"look_at": NEVER}}, {"gone": {}})


def after_answer(
    product: Record,
    source: Record,
    own: Record | None,
    listing: Listing,
    numbers: Numbers,
    before: Numbers,
    now: datetime,
    *,
    lost_already: bool,
) -> Found:
    """`before` has the exchange rates of the last look, so that it is clear what has changed."""
    there: Record = {"gone_since": ""}
    if source.get("title") and not same_product(source["title"], listing.title):
        return Found({"$set": {"look_at": NEVER}, "$unset": there}, {"changed": {}})
    if listing.price_minor is None or listing.currency != source["cost_currency"]:
        return Found({"$set": {"look_at": now + EVERY}, "$unset": there})
    # A day of delivery from an earlier answer would be wrong by now.
    kept = (source.get("facts") or {}).items()
    known = {name: value for name, value in kept if name not in ("at", "delivery")}
    facts = listing.facts.or_else(Facts.model_validate(known)).model_dump(exclude_none=True)
    fresh: Record = {
        "looked_at": now,
        "look_at": now + EVERY,
        "now_minor": listing.price_minor,
        "title": listing.title,
        **({"facts": {**facts, "at": now}} if facts else {}),
        **({"weight_grams": listing.weight_grams} if listing.weight_grams else {}),
    }
    versions = _versions(source, listing)
    if versions:
        fresh["now_variant_costs"] = versions
    else:
        there["now_variant_costs"] = ""
    changes: dict[str, Record] = {}
    if rose := dearer(source, listing, versions):
        changes["dearer"] = {
            "before_minor": rose[0], "after_minor": rose[1], "currency": listing.currency,
        }  # fmt: skip
    if why := _loss(product, source, {**source, **fresh}, own, numbers, before, now, lost_already):
        changes["loss"] = {"because": why}
    return Found({"$set": fresh, "$unset": there}, changes)


def _versions(source: Record, listing: Listing) -> list[Record]:
    """The new prices of the versions, if they still have the names that we know."""
    known = [one["choices"] for one in source.get("variant_costs", [])]
    if not known:
        return []
    _, variants = options_of(listing, {})
    return [
        {"choices": one["choices"], "cost_minor": one["price_minor"]}
        for one in variants
        if one["price_minor"] and one["choices"] in known
    ]


def _loss(
    product: Record,
    old: Record,
    new: Record,
    own: Record | None,
    numbers: Numbers,
    before: Numbers,
    now: datetime,
    lost_already: bool,
) -> str | None:
    """Why the owner loses money now, and did not before. A loss that they chose is no news."""
    prices = {key: one.now for key, one in asked(product, now).items()}
    agreed = {k: v for k, v in old.items() if k not in ("now_minor", "now_variant_costs")}

    def left(source: Record, money: Numbers) -> int:
        return worst(product, source, own, money, prices).left

    if left(new, numbers) >= 0:
        return None
    because = "supplier" if left(new, before) < 0 else "money"
    if lost_already:
        return because
    if left(agreed, before) < 0:
        return None
    day = datetime.fromisoformat(numbers.rates.day).replace(tzinfo=UTC)
    return None if because == "money" and now - day > OLD_RATES else because


class Looker:
    """Looks at one product after the other."""

    def __init__(
        self,
        data: LookData,
        answers: AnswerData,
        search: MarketplaceSearch,
        operator: str = "",
    ) -> None:
        self._data, self._answers, self._search = data, answers, search
        self._operator = operator  # their own stores need no plan

    async def round(self, now: datetime) -> int:
        """The products that are due, those first that nobody has looked at for longest."""
        due = await self._data.due(now, now - EVERY, self._search.name, self._operator, AT_ONCE)
        done = 0
        for store, source in due:
            if not await self._answers.may_look(now):
                break
            token = _moment(now + NO_ANSWER)
            # Written down first. So two workers never pay for the same look.
            if await self._data.take(source, token):
                done += await self.look(store, {**source, "look_at": token}, now)
        return done

    async def asked(self, now: datetime) -> int:
        """Those that an owner is waiting for."""
        done = 0
        while found := await self._data.take_asked(self._search.name, _moment(now + NO_ANSWER)):
            store, source = found
            if not await self.look(store, source, now, fresh=True):
                # It does not count as today's.
                await store.update_one(
                    "product_sources", {"_id": source["_id"]}, {"$unset": {"asked_at": ""}}
                )
            done += 1
        return done

    async def look(
        self, store: StoreData, source: Record, now: datetime, *, fresh: bool = False
    ) -> bool:
        """Whether there was an answer. Raises SearchRefused if there will be none today."""
        if not await self._answers.take_look(now):
            return False
        try:
            listing = await self._ask(source, fresh)
        except ListingGone:  # this answer is paid for, too
            await self._save(store, source, after_gone(source, now), now)
            return True
        except SearchUnavailable as problem:
            await self._answers.give_look_back(now)
            logger.warning("no answer about a supplier's price", extra={"reason": str(problem)})
            return False
        except SearchRefused:
            await self._answers.give_look_back(now)
            if fresh:
                await store.update_one(
                    "product_sources", {"_id": source["_id"]}, {"$unset": {"asked_at": ""}}
                )
            raise
        if listing is None:  # paid for, and nobody can read it. Asking soon again helps nobody.
            await self._save(store, source, Found({"$set": {"look_at": now + EVERY}}), now)
            return True
        await self._save(store, source, await self._compare(store, source, listing, now), now)
        return True

    async def _ask(self, source: Record, fresh: bool) -> Listing | None:
        only = {"fresh": True} if fresh else {}
        return await self._search.get_details(source["marketplace"], source["listing_id"], **only)

    async def _compare(
        self, store: StoreData, source: Record, listing: Listing, now: datetime
    ) -> Found:
        same = {"product_id": source["product_id"]}
        product = await store.find_one("products", {"_id": source["product_id"]})
        if product is None:
            return Found({"$set": {"look_at": NEVER}})
        own = await store.find_one("product_costs", same)
        numbers = await numbers_of(store)
        last = source.get("looked_at") or source["found_at"]
        before = replace(numbers, rates=await rates_before(store.rates, last))
        lost = await store.find_one("source_changes", {**same, "what": "loss", "open": True})
        return after_answer(
            product, source, own, listing, numbers, before, now, lost_already=lost is not None
        )

    async def _save(self, store: StoreData, source: Record, found: Found, now: datetime) -> None:
        """All of it, or nothing if somebody else has looked in the meantime."""
        same = {"product_id": source["product_id"]}
        parts: list[Change | Insert | Remove] = [
            Change(
                "product_sources",
                {"_id": source["_id"], "look_at": source["look_at"]},
                found.source,
                required=True,
            )
        ]
        if found.changes is not None:
            there = {
                one["what"]
                for one in await store.find("source_changes", {**same, "open": True}, limit=10)
            }
            # What does not hold any more is no news either.
            over = {**same, "open": True, "what": {"$nin": list(found.changes)}}
            parts.append(Remove("source_changes", over))
            for what, details in found.changes.items():
                if what in there:
                    query = {**same, "what": what, "open": True}
                    if details:
                        parts.append(Change("source_changes", query, {"$set": details}))
                else:
                    new = {"_id": uuid4(), **same, "what": what, "at": now, "open": True}
                    parts.append(Insert("source_changes", [{**new, **details}]))
        try:
            await store.save_together(*parts)
        except (ConditionFailed, DuplicateRecord):
            logger.info("somebody else has looked at this product")


def _moment(when: datetime) -> datetime:
    """As the database keeps it, in whole milliseconds, so that it is found again."""
    return when.replace(microsecond=when.microsecond // 1000 * 1000)


def seen(change: Record, source: Record | None, now: datetime) -> Record | None:
    """What the owner's "I have seen it" changes at the source. The selling price stays."""
    if source is None or change["what"] == "gone":
        return None
    if change["what"] == "changed":  # they say that it is right, whatever it is called now
        return {"$set": {"look_at": now + EVERY}, "$unset": {"title": ""}}
    if "now_minor" not in source:
        return None
    versions = source.get("now_variant_costs")
    if versions:
        newer = {str(one["choices"]): one for one in versions}
        versions = [newer.get(str(one["choices"]), one) for one in source["variant_costs"]]
    return {
        "$set": {
            "cost_minor": source["now_minor"],
            **({"variant_costs": versions} if versions else {}),
        }
    }


async def keep_looking(looker: Looker, data: LookData, *, mail: bool) -> None:
    """Runs in the worker until it is cancelled."""
    clock = asyncio.get_running_loop().time
    due = clock()
    while True:
        try:
            await looker.asked(datetime.now(UTC))
            if clock() >= due:
                due = clock() + ROUND
                await looker.round(datetime.now(UTC))
        except SearchRefused as refused:  # the alarm for the operator is in health/outside.py
            due = clock() + REST
            logger.warning("no looks at suppliers' prices today", extra={"reason": refused.code})
        except Exception:
            logger.exception("could not look at suppliers' prices")
        if mail:
            try:
                await data.tell_owners(datetime.now(UTC))
            except Exception:
                logger.exception("could not tell owners about their suppliers")
        await asyncio.sleep(PAUSE)
