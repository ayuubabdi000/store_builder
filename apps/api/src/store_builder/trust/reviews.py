"""What an owner reads about the rules, and how they object (006, FR-501, FR-503)."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BeforeValidator, Field

from store_builder.agents.schemas import Strict
from store_builder.core.database import Record, RuleData
from store_builder.core.errors import AppError, not_found
from store_builder.trust.checking import standing
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.text import clean_text

router = APIRouter(prefix="/workspaces/{workspace_id}/reviews", tags=["rules"])
public_router = APIRouter(tags=["rules"])


class Both(Strict):
    en: str
    so: str


class PublicRule(Strict):
    name: Both
    text: Both


class PublicRules(Strict):
    changed_at: datetime | None
    rules: list[PublicRule]


class ReviewView(Strict):
    id: UUID
    rule: Both
    text: Both
    about: Literal["brief", "product"]
    product: str | None  # its name
    state: Literal["waiting", "refused"]
    answer: str | None  # of the operator
    objected: bool
    can_object: bool


class Objection(Strict):
    text: Annotated[str, BeforeValidator(lambda v: clean_text(v) if isinstance(v, str) else v)] = (
        Field(min_length=3, max_length=500)
    )


@public_router.get("/rules")
async def rules(request: Request) -> PublicRules:
    """For everybody, before they begin. The words behind them are not named."""
    data: RuleData = request.app.state.rules
    found = [one for one in await data.all() if one["on"]]
    return PublicRules(
        changed_at=max((one["changed_at"] for one in found), default=None),
        rules=[PublicRule(name=one["name"], text=one["text"]) for one in found],
    )


def _can_object(review: Record) -> bool:
    return review["state"] == "refused" and "objection" not in review


@router.get("")
async def read(workspace: Workspace) -> list[ReviewView]:
    """Only what still stands in the way."""
    store = workspace.store
    known = {one["_id"]: one for one in await store.rules.all()}
    open_ones = [one for one in await standing(store) if one["state"] != "allowed"]
    ids = [one["product_id"] for one in open_ones if one["product_id"]]
    found = await store.find("products", {"_id": {"$in": ids}, "status": {"$ne": "archived"}})
    names: dict[Any, str] = {one["_id"]: one["name"] for one in found}
    return [
        ReviewView(
            id=one["_id"],
            rule=known[one["rule_id"]]["name"],
            text=known[one["rule_id"]]["text"],
            about=one["about"],
            product=names.get(one["product_id"]),
            state=one["state"],
            answer=one.get("answer"),
            objected="objection" in one,
            can_object=_can_object(one),
        )
        for one in open_ones
        if one["rule_id"] in known and (one["product_id"] is None or one["product_id"] in names)
    ]


@router.post("/{review_id}/objection", status_code=204)
async def object_to(review_id: UUID, body: Objection, workspace: Workspace) -> None:
    """Once. Then the operator decides."""
    store = workspace.store
    mine = {one["_id"]: one for one in await store.rules.of_store(store.store_id)}
    review = mine.get(review_id)
    if review is None:
        raise not_found()
    if not _can_object(review) or not await store.rules.object(review_id, body.text):
        raise AppError(
            409,
            "already_objected",
            "You have told us already.",
            "Wait for the answer. You find it here.",
            work_saved=True,
        )
