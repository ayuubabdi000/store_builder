"""Public reviews of products (006, FR-527 to FR-529).

Only whoever has the private page of a delivered real order can write one. All of them are shown,
the good and the bad. The owner can answer and report them, and nothing else. There is no way here
for an owner to remove, sort, or hide one, and there must never be.
"""

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BeforeValidator, Field

from store_builder.agents.schemas import Strict
from store_builder.core.database import DuplicateRecord, Language, Record, StoreData
from store_builder.core.errors import AppError, not_found
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.text import clean_text

router = APIRouter(prefix="/workspaces/{workspace_id}/product-reviews", tags=["reviews"])
MOST_TEXT = 1000
MOST = 200  # that are shown together
SHOWN: Record = {"state": "shown"}
Trouble = Literal["review_wrong", "review_contact", "review_twice", "review_late"]
Reason = Literal["insult", "names_somebody", "no_review"]
# A number to call, an email address, or a web address. Most insults and advertising need one.
CONTACT = re.compile(
    r"@|https?:|www\.|\b[\w-]+\.(?:com|net|org|info|io|so|shop|store|me)\b|(?:\d[\s().-]*){7}",
    re.IGNORECASE,
)


class Stars(Strict):
    count: int
    average: float  # with one digit


class PublicReview(Strict):
    """What everybody sees. No name, no day, and no order."""

    stars: int
    text: str
    language: Language
    month: str  # such as 2027-01
    reply: str | None  # of the owner


def month_of(at: datetime) -> str:
    return f"{at:%Y-%m}"


async def stars_of(store: StoreData) -> dict[UUID, Stars]:
    """For all products with at least one review."""
    group = {"_id": "$product_id", "count": {"$sum": 1}, "average": {"$avg": "$stars"}}
    found = await store.aggregate("product_reviews", [{"$match": SHOWN}, {"$group": group}])
    return {
        one["_id"]: Stars(count=one["count"], average=round(one["average"], 1)) for one in found
    }


async def reviews_of(store: StoreData, product_id: UUID) -> list[PublicReview]:
    """The newest first, always."""
    query = {**SHOWN, "product_id": product_id}
    found = await store.find("product_reviews", query, sort=[("at", -1), ("_id", 1)], limit=MOST)
    return [
        PublicReview(
            stars=one["stars"],
            text=one["text"],
            language=one["language"],
            month=month_of(one["at"]),
            reply=(one.get("reply") or {}).get("text"),
        )
        for one in found
    ]


# The shopper, on the private page of an order


def can_write(order: Record) -> bool:
    until = order["details_until"]
    known = until is not None and until > datetime.now(UTC)
    return known and not order["is_test"] and order.get("step") == "delivered"


async def of_order(store: StoreData, order: Record) -> dict[UUID, Record]:
    found = await store.find("product_reviews", {"order_id": order["_id"]}, limit=100)
    return {one["product_id"]: one for one in found}


async def _written_before(store: StoreData, order: Record, product_id: UUID) -> bool:
    """The same phone number counts once for each product. Nothing is kept only for this."""
    same = {"customer_phone": order["customer_phone"], "_id": {"$ne": order["_id"]}}
    others = await store.find("orders", same, limit=1000)
    query = {"product_id": product_id, "order_id": {"$in": [one["_id"] for one in others]}}
    return bool(others) and await store.find_one("product_reviews", query) is not None


async def write(
    store: StoreData, order: Record, given: Mapping[str, str], language: Language
) -> Trouble | None:
    """Nothing if it was saved, and otherwise the word for what is wrong."""
    products = {str(line["product_id"]): line["product_id"] for line in order["items"]}
    product_id = products.get(given.get("product", ""))
    stars, text = given.get("stars", ""), clean_text(given.get("text", ""))
    if not can_write(order):
        return "review_late"
    if product_id is None or not re.fullmatch(r"[1-5]", stars) or len(text) > MOST_TEXT:
        return "review_wrong"
    if given.get("public") != "yes":
        return "review_wrong"
    if CONTACT.search(text):
        return "review_contact"
    if await _written_before(store, order, product_id):
        return "review_twice"
    review = {
        "_id": uuid4(),
        "product_id": product_id,
        "order_id": order["_id"],
        "stars": int(stars),
        "text": text,
        "language": language,
        "state": "shown",
        "at": datetime.now(UTC),
    }
    try:
        await store.insert("product_reviews", review)
    except DuplicateRecord:
        pass  # the button was pressed twice
    return None


async def take_back(store: StoreData, order: Record, product: str) -> bool:
    """At any time. A review that was removed for a reason stays removed, without its words."""
    products = {str(line["product_id"]): line["product_id"] for line in order["items"]}
    if (product_id := products.get(product)) is None:
        return False
    mine = {"order_id": order["_id"], "product_id": product_id}
    await store.delete("product_reviews", {**mine, **SHOWN})
    await store.update_one("product_reviews", {**mine, "state": "removed"}, {"$set": {"text": ""}})
    return True


# The owner


class Report(Strict):
    reason: Reason
    state: Literal["waiting", "kept", "removed"]
    why: str | None = None


class OwnerReview(PublicReview):
    id: UUID
    product: str
    shown: bool
    report: Report | None


class OwnerReviews(Strict):
    count: int
    average: float | None
    reviews: list[OwnerReview]


class Reply(Strict):
    text: Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)] = (
        Field(min_length=1, max_length=MOST_TEXT)
    )


class NewReport(Strict):
    reason: Reason


async def _view(store: StoreData) -> OwnerReviews:
    found = await store.find("product_reviews", {}, sort=[("at", -1), ("_id", 1)], limit=MOST)
    ids = {"_id": {"$in": [one["product_id"] for one in found]}}
    names = {one["_id"]: one["name"] for one in await store.find("products", ids, limit=MOST)}
    stars = [one["stars"] for one in found if one["state"] == "shown"]
    return OwnerReviews(
        count=len(stars),
        average=round(sum(stars) / len(stars), 1) if stars else None,
        reviews=[_one(one, names.get(one["product_id"], "")) for one in found],
    )


def _one(review: Record, product: str) -> OwnerReview:
    report: Any = review.get("report")
    return OwnerReview(
        id=review["_id"],
        product=product,
        stars=review["stars"],
        text=review["text"],
        language=review["language"],
        month=month_of(review["at"]),
        reply=(review.get("reply") or {}).get("text"),
        shown=review["state"] == "shown",
        report=Report(**{k: report[k] for k in Report.model_fields if k in report})
        if report
        else None,
    )


@router.get("")
async def read(workspace: Workspace) -> OwnerReviews:
    return await _view(workspace.store)


@router.put("/{review_id}/reply")
async def reply(review_id: UUID, body: Reply, workspace: Workspace) -> OwnerReviews:
    """Everybody reads it below the review. It can be changed."""
    store = workspace.store
    if CONTACT.search(body.text):
        raise AppError(
            422, "invalid_input", "Some details need fixing.",
            "Answer without a phone number, an email address, or a web address.",
            fields={"text": "No numbers or addresses to contact somebody."},
        )  # fmt: skip
    new = {"$set": {"reply": {"text": body.text, "at": datetime.now(UTC)}}}
    if await store.update_one("product_reviews", {"_id": review_id, **SHOWN}, new) is None:
        raise not_found()
    return await _view(store)


@router.post("/{review_id}/report")
async def report(review_id: UUID, body: NewReport, workspace: Workspace) -> OwnerReviews:
    """It stays visible until the operator has decided."""
    store = workspace.store
    first = {"_id": review_id, **SHOWN, "report": {"$exists": False}}
    new = {"reason": body.reason, "at": datetime.now(UTC), "state": "waiting"}
    if await store.update_one("product_reviews", first, {"$set": {"report": new}}) is None:
        if await store.find_one("product_reviews", {"_id": review_id}) is None:
            raise not_found()
        raise AppError(
            409, "reported_already", "You have reported this review already.",
            "You find the answer here.", work_saved=True,
        )  # fmt: skip
    return await _view(store)


def average_text(reviews: Sequence[PublicReview]) -> str:
    return f"{sum(one.stars for one in reviews) / len(reviews):.1f}"
