"""Compares what owners write with the rules about what may be sold (006, FR-502, FR-504).

Fixed words refuse, and only the clear ones. Everything unclear waits for a person. An AI can only
ask for a person as well. So every refusal has a rule that can be read.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError

AROUND = 60  # letters beside a found word that the operator sees
SHOWN = 200
BRIEF = ("description", "category", "target_customers", "business_name", "style")


@dataclass(frozen=True)
class Found:
    rule: Record
    clear: bool
    words: str  # with a little of the text around them


def plain(text: str) -> str:
    """Only small letters, digits, and single spaces, with a space at both ends."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    kept = "".join(one for one in letters if not unicodedata.combining(one))
    return f" {re.sub(r'[^a-z0-9]+', ' ', kept).strip()} "


def _place(text: str, words: Iterable[str]) -> tuple[int, int] | None:
    for one in words:
        wanted = plain(one)
        if len(wanted) > 2 and (at := text.find(wanted)) >= 0:
            return at, at + len(wanted)
    return None


def look(text: str, rules: Sequence[Record]) -> list[Found]:
    """Whole words only: a "drugstore" has no drugs in it. At most one find for each rule."""
    whole, finds = plain(text), []
    for rule in rules:
        if not rule["on"]:
            continue
        left = whole
        for harmless in rule["except"]:
            left = left.replace(plain(harmless), "  ")
        for clear, words in ((True, rule["clear"]), (False, rule["unclear"])):
            if place := _place(left, words):
                begin, end = max(0, place[0] - AROUND), place[1] + AROUND
                finds.append(Found(rule, clear, left[begin:end].strip()[:SHOWN]))
                break
    return finds


def brief_text(brief: Mapping[str, Any]) -> str:
    return " . ".join(str(brief.get(name) or "") for name in BRIEF)


def product_text(product: Mapping[str, Any]) -> str:
    facts = [f"{one['name']} {one['value']}" for one in product.get("attributes", [])]
    return " . ".join([product["name"], product["description"], product["category"], *facts])


def _valid(review: Record | None, rule: Record) -> Record | None:
    """An answer holds until its rule changes."""
    if review and review["state"] != "waiting" and review["decided_at"] < rule["changed_at"]:
        return None
    return review


async def _answer(
    store: StoreData,
    find: Found,
    reviews: Sequence[Record],
    about: Literal["brief", "product"],
    product_id: UUID | None = None,
    *,
    refuses: bool = True,
) -> Record:
    """What holds for this find: an earlier answer, or a new question."""
    rule = find.rule

    def earlier(kind: str, product: UUID | None) -> Record | None:
        mine = (
            one for one in reviews
            if (one["rule_id"], one["about"], one["product_id"]) == (rule["_id"], kind, product)
        )  # fmt: skip
        return _valid(next(mine, None), rule)

    # A yes to the business is a yes to its products.
    whole = earlier("brief", None)
    if whole and whole["state"] == "allowed":
        return whole
    if same := earlier(about, product_id):
        return same
    state = "refused" if find.clear and refuses else "waiting"
    now = datetime.now(UTC)
    fields: Record = {"found": find.words, "by": "word" if refuses else "new_rule", "at": now}
    if state == "refused":
        fields["decided_at"] = now
    return await store.rules.ask(store.store_id, rule["_id"], about, product_id, state, fields)


def _raised_now(brief: Mapping[str, Any], review: Record, rules: Sequence[Record]) -> bool:
    """What an AI has asked about has no word in the text. It holds for the brief that it read."""
    on = any(one["_id"] == review["rule_id"] and one["on"] for one in rules)
    since = brief.get("submitted_at")
    asked: bool = review["about"] == "brief" and review["by"] == "agent"
    return on and asked and (since is None or review["at"] >= since)


async def check_brief(
    store: StoreData, brief: Mapping[str, Any], *, refuses: bool = True
) -> list[Record]:
    """Every question about the business, with its state. `refuses` is off for stores online."""
    rules, reviews = await store.rules.all(), await store.rules.of_store(store.store_id)
    finds = look(brief_text(brief), rules)
    answers = [await _answer(store, one, reviews, "brief", refuses=refuses) for one in finds]
    seen = {one["_id"] for one in answers}
    raised = [one for one in reviews if _raised_now(brief, one, rules)]
    return answers + [one for one in raised if one["_id"] not in seen]


async def check_products(store: StoreData, *, after_change: bool = False) -> list[Record]:
    """Keeps forbidden products from shoppers, and frees the others. The store stays open.

    In a store that is online, an unclear product also waits. Before that, nobody can see it, and
    the preview shows it. After a changed rule it stays, until a person has looked.
    """
    rules, reviews = await store.rules.all(), await store.rules.of_store(store.store_id)
    online = bool((await store.about()).get("public_access"))
    answers = []
    for product in await store.find("products", {"status": {"$ne": "archived"}}, limit=300):
        held = None
        for find in look(product_text(product), rules):
            refuses = find.clear or not after_change
            review = await _answer(store, find, reviews, "product", product["_id"], refuses=refuses)
            answers.append(review)
            waits = review["state"] == "waiting" and review["by"] == "word"
            if review["state"] == "refused" or (waits and (online or "objection" in review)):
                held = find.rule["_id"]
        if held != product.get("held"):
            change = {"$set": {"held": held}} if held else {"$unset": {"held": ""}}
            await store.update_one("products", {"_id": product["_id"]}, change)
    return answers


async def standing(store: StoreData) -> list[Record]:
    """The questions that still have a reason in what the owner wrote. Changes nothing."""
    rules, reviews = await store.rules.all(), await store.rules.of_store(store.store_id)
    brief = await store.find_one("briefs", {}) or {}
    reasons = {(one.rule["_id"], None) for one in look(brief_text(brief), rules)}
    for product in await store.find("products", {"status": {"$ne": "archived"}}, limit=300):
        finds = look(product_text(product), rules)
        reasons |= {(one.rule["_id"], product["_id"]) for one in finds}
    return [
        one
        for one in reviews
        if (one["rule_id"], one["product_id"]) in reasons or _raised_now(brief, one, rules)
    ]


def forbidden(rule: Record) -> AppError:
    return AppError(
        409,
        "forbidden",
        f"Store Builder may not help with this: {rule['name']['en']}.",
        "Change your brief, or tell us on this page why it is a mistake.",
        work_saved=True,
    )


async def need_allowed_brief(store: StoreData, brief: Mapping[str, Any]) -> None:
    """Refuses clear cases before any work begins. Unclear ones go on until publishing."""
    for one in await check_brief(store, brief):
        if one["state"] == "refused":
            raise forbidden(await _rule_of(store, one))


async def need_allowed_store(store: StoreData) -> None:
    """Before each publication. A held product is only kept out, and stops nothing."""
    brief = await store.find_one("briefs", {}) or {}
    answers = await check_brief(store, brief)
    for one in answers:
        if one["state"] == "refused":
            raise forbidden(await _rule_of(store, one))
    answers += await check_products(store)
    if any(one["state"] == "waiting" for one in answers):
        raise AppError(
            409,
            "review_needed",
            "Somebody has to look at your store first.",
            "Something in it could be against our rules. You find the answer here, and you do "
            "not have to do anything.",
            work_saved=True,
        )


async def _rule_of(store: StoreData, review: Record) -> Record:
    return next(one for one in await store.rules.all() if one["_id"] == review["rule_id"])


async def check_after_change(store: StoreData) -> None:
    """A store that is online, after a rule has changed. No program closes it (R3)."""
    if brief := await store.find_one("briefs", {}):
        await check_brief(store, brief, refuses=False)
    await check_products(store, after_change=True)
