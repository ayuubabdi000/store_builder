"""The operator's overview (contracts/operator-api.md).

Whoever is not the operator never gets here: `gate` answers as for an address that does not exist.
"""

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from pydantic import Field, StringConstraints, model_validator

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, session_key
from store_builder.auth.service import find_user, limit_attempts
from store_builder.commerce.selling import incomplete, missing_parts, ways
from store_builder.core.config import Settings
from store_builder.core.database import (
    AccessData,
    AccountData,
    OperatorData,
    Record,
    RuleData,
    SignUpData,
)
from store_builder.core.errors import AppError, error_response, not_found
from store_builder.core.events import new_event
from store_builder.health.status import look
from store_builder.operator.command import Refused, invite, link
from store_builder.operator.credits import account_credits, dear_kinds
from store_builder.operator.credits import router as credit_router
from store_builder.operator.mail import router as mail_router
from store_builder.operator.plans import router as plan_router
from store_builder.operator.proof import step_of
from store_builder.operator.searching import router as searching_router
from store_builder.operator.servers import router as server_router
from store_builder.operator.traffic import router as traffic_router
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.trust import checking
from store_builder.usage.limits import NORMAL, is_operator, month_of

logger = logging.getLogger(__name__)
PREFIX = "/operator"
router = APIRouter(prefix=PREFIX, tags=["operator"])
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
LongReason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
Whole = Annotated[int, Field(ge=0, le=100_000)]


def data_of(request: Request) -> OperatorData:
    found: OperatorData = request.app.state.operator
    return found


async def gate(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Runs before every address of the overview."""
    settings: Settings = request.app.state.settings
    token = request.cookies.get(
        "__Host-sb_session" if settings.app_env == "production" else "sb_session"
    )
    user = await find_user(request.app.state.accounts, token) if token else None
    ready = bool(settings.operator_secret.get_secret_value())
    if user is None or not ready or not is_operator(settings, user.email):
        return error_response(not_found())
    request.state.operator_id = user.id
    proving = request.method == "POST" and request.url.path.endswith(f"{PREFIX}/proof")
    if not proving and not await data_of(request).proved(session_key(request)):
        return error_response(
            AppError(
                403, "proof_needed", "Show first that it is you.", "Type the code of your app."
            )
        )
    return await call_next(request)


class Code(Strict):
    code: str = Field(pattern=r"^\d{6}$")


@router.post("/proof", status_code=204)
async def prove(body: Code, request: Request, accounts: Accounts) -> None:
    await limit_attempts(accounts, ("operator-code", "all", 5))
    settings: Settings = request.app.state.settings
    step = step_of(settings.operator_secret.get_secret_value(), body.code)
    data = data_of(request)
    if step is None or not await data.use_code(step):
        raise AppError(
            403, "wrong_code", "That code is not right.", "Wait for the next one, and try again."
        )
    await data.prove(session_key(request))
    logger.info("operator signed in")


@router.get("/overview")
async def overview(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    now = datetime.now(UTC)
    parts = await look(settings, request.app.state.mongo, now)
    numbers = await data_of(request).numbers(now)
    return {**numbers, "parts": parts, "dear": await dear_kinds(request)}


class Search(Strict):
    text: str = Field(min_length=1, max_length=100)


@router.get("/accounts")
async def accounts(request: Request, page: Annotated[int, Field(ge=1, le=10_000)] = 1) -> Record:
    return await data_of(request).accounts(month_of(datetime.now(UTC)), page)


@router.post("/accounts/search")
async def search(body: Search, request: Request) -> Record:
    return await data_of(request).accounts(month_of(datetime.now(UTC)), 1, body.text)


async def _account(request: Request, account_id: UUID) -> Record:
    found = await data_of(request).account(account_id, month_of(datetime.now(UTC)))
    if found is None:
        raise not_found()
    return found


@router.get("/accounts/{account_id}")
async def account(account_id: UUID, request: Request) -> Record:
    found = await _account(request, account_id)
    return {**found, "normal": NORMAL, "credits": await account_credits(request, account_id)}


class Block(Strict):
    reason: Reason


@router.post("/accounts/{account_id}/block", status_code=204)
async def block_account(account_id: UUID, body: Block, request: Request) -> None:
    await _account(request, account_id)
    if account_id == request.state.operator_id:
        raise AppError(409, "yourself", "This is your own account.", "Choose another one.")
    await data_of(request).block_account(account_id, body.reason)
    access: AccessData = request.app.state.access
    await access.note("blocked", account_id, reason=body.reason)
    found = await access.user({"_id": account_id})
    settings: Settings = request.app.state.settings
    if found and settings.mail_provider != "off":
        await access.tell("blocked", found["email"], account_id)


@router.delete("/accounts/{account_id}/block", status_code=204)
async def unblock_account(account_id: UUID, request: Request) -> None:
    await _account(request, account_id)
    await data_of(request).unblock_account(account_id, _places(request))
    await request.app.state.access.note("unblocked", account_id)


@router.post("/accounts/{account_id}/second-step/remove", status_code=204)
async def remove_second_step(account_id: UUID, body: Block, request: Request) -> None:
    """For somebody who has lost the phone and the spare codes. Make sure first who it is."""
    await _account(request, account_id)
    accounts: AccountData = request.app.state.accounts
    if not await accounts.end_second_step(account_id):
        raise AppError(409, "not_on", "The second step is not on.", "Load the page again.")
    access: AccessData = request.app.state.access
    await access.note("second_step_removed", account_id, reason=body.reason)
    found = await access.user({"_id": account_id})
    settings: Settings = request.app.state.settings
    if found and settings.mail_provider != "off":
        await access.tell("second_removed", found["email"], account_id)


def _places(request: Request) -> int | None:
    settings: Settings = request.app.state.settings
    return MOST_SHOPS if settings.deployment_provider == "server" else None


async def _store(request: Request, store_id: UUID) -> UUID:
    """The owner of a store that exists."""
    owner = await data_of(request).owner_of(store_id)
    if owner is None:
        raise not_found()
    return owner


@router.post("/stores/{store_id}/block", status_code=204)
async def block_store(store_id: UUID, body: Block, request: Request) -> None:
    owner = await _store(request, store_id)
    await data_of(request).block_store(store_id, body.reason)
    await request.app.state.access.note("blocked", owner, on_store=store_id, reason=body.reason)


@router.delete("/stores/{store_id}/block", status_code=204)
async def unblock_store(store_id: UUID, request: Request) -> None:
    owner = await _store(request, store_id)
    await data_of(request).unblock_store(store_id, _places(request))
    await request.app.state.access.note("unblocked", owner, on_store=store_id)


class Limits(Strict):
    stores: Whole | None = None
    online: Whole | None = None
    ai: Whole | None = None
    searches: Whole | None = None
    pictures: Whole | None = None

    def given(self) -> dict[str, int]:
        return self.model_dump(exclude_none=True)


@router.put("/accounts/{account_id}/limits")
async def own_limits(account_id: UUID, body: Limits, request: Request) -> dict[str, int]:
    """What is left out follows the normal limits."""
    await _account(request, account_id)
    await data_of(request).set_limits(account_id, body.given())
    await request.app.state.access.note("limits_changed", account_id)
    return body.given()


@router.get("/reports")
async def reports(request: Request) -> list[Record]:
    return await data_of(request).reports()


class Decision(Strict):
    decision: Literal["kept", "blocked"]
    note: Reason


@router.post("/stores/{store_id}/reports", status_code=204)
async def decide(store_id: UUID, body: Decision, request: Request) -> None:
    """Decides about all new reports of one store. The owner sees the note only when blocked."""
    owner = await _store(request, store_id)
    await data_of(request).decide(store_id, body.decision, body.note)
    note = request.app.state.access.note
    await note("report_decided", owner, on_store=store_id, reason=f"{body.decision}: {body.note}")


class ReviewDecision(Strict):
    decision: Literal["kept", "removed"]
    why: Reason  # the owner reads it, and the shopper too if it is removed


@router.get("/product-reviews")
async def reported_reviews(request: Request) -> list[Record]:
    return await data_of(request).reported_reviews()


@router.post("/product-reviews/{review_id}", status_code=204)
async def decide_reported(review_id: UUID, body: ReviewDecision, request: Request) -> None:
    store_id = await data_of(request).decide_review(review_id, body.decision, body.why)
    if store_id is None:
        raise AppError(
            409, "decided_already", "This was decided in the meantime.", "Look at the list again."
        )
    owner = await data_of(request).owner_of(store_id)
    note = request.app.state.access.note
    reason = f"{body.decision}: {body.why}"
    await note("product_review_decided", owner, on_store=store_id, reason=reason)


@router.get("/requests")
async def requests(request: Request) -> dict[str, list[Record]]:
    """Stores that asked for real orders, and those that may take them (FR-406)."""
    return await data_of(request).real_stores()


async def _real(request: Request, store_id: UUID) -> tuple[Record, Record]:
    """The store, and its ways to sell, with what is missing by now."""
    found = await data_of(request).real_store(store_id)
    if found is None:
        raise not_found()
    about, store = found
    user = await request.app.state.accounts.about_user(about["account_id"]) or {}
    selling = await ways(store)
    missing = missing_parts(selling, about, "confirmed_at" in user)
    shown = ("methods", "areas", "collect", "returns", "return_days", "pay_hours")
    return about, {**{name: selling[name] for name in shown}, "missing": missing}


@router.get("/requests/{store_id}")
async def one_request(store_id: UUID, request: Request) -> Record:
    """With the payment details, because judging them is the reason for the decision."""
    about, selling = await _real(request, store_id)
    note = request.app.state.access.note
    await note("payment_details_seen", about["account_id"], on_store=store_id)
    return {**about, **selling}


class RealDecision(Strict):
    decision: Literal["given", "refused", "stopped"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""

    @model_validator(mode="after")
    def no_without_a_reason(self) -> Self:
        if self.decision != "given" and len(self.reason) < 3:
            raise ValueError("Write a reason. The owner reads it.")
        return self


@router.post("/stores/{store_id}/real", status_code=204)
async def decide_real(store_id: UUID, body: RealDecision, request: Request) -> None:
    await _store(request, store_id)
    before = "given" if body.decision == "stopped" else "asked"
    found = await data_of(request).real_store(store_id)
    if found is None or found[0]["real"]["state"] != before:
        raise _nothing_asked()
    about, selling = await _real(request, store_id)
    settings: Settings = request.app.state.settings
    if body.decision == "given":
        if not settings.terms_version:
            raise AppError(
                409,
                "terms_missing",
                "There are no terms in force yet.",
                "Real orders need approved terms and a privacy text first.",
                work_saved=True,
            )
        if settings.real_orders == "off":
            raise AppError(
                409,
                "not_ready",
                "Real orders are not switched on yet.",
                "The server guide says when to set REAL_ORDERS.",
                work_saved=True,
            )
        if selling["missing"]:
            raise incomplete(selling["missing"])
    reason = "" if body.decision == "given" else body.reason
    event = new_event("real.decided", decision=body.decision)
    if not await data_of(request).set_real(store_id, before, body.decision, reason, event):
        raise _nothing_asked()
    access: AccessData = request.app.state.access
    await access.note(
        f"real_{body.decision}", about["account_id"], on_store=store_id, reason=reason
    )
    if settings.mail_provider != "off":
        await access.tell("real_decided", about["email"], about["account_id"])


def _nothing_asked() -> AppError:
    return AppError(
        409, "nothing_asked", "This changed in the meantime.", "Look at the store again."
    )


class Words(Strict):
    en: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    so: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
Phrases = Annotated[list[Phrase], Field(max_length=100)]


class RuleBody(Strict):
    name: Words
    text: Words
    clear: Phrases
    unclear: Phrases
    harmless: Phrases  # "except" in the database, which is no name in Python
    on: bool


class ChangedRule(RuleBody):
    revision: int = Field(ge=1)


def rules_of(request: Request) -> RuleData:
    found: RuleData = request.app.state.rules
    return found


def _saved(rule_id: UUID, body: RuleBody) -> Record:
    fields = body.model_dump(exclude={"revision", "harmless"})
    return {"_id": rule_id, **fields, "except": body.harmless}


@router.get("/rules")
async def rules(request: Request) -> list[Record]:
    """All of them with their words, which nobody else sees."""
    return [
        {**{k: v for k, v in one.items() if k not in ("_id", "except")},
         "id": one["_id"], "harmless": one["except"]}
        for one in await rules_of(request).all()
    ]  # fmt: skip


@router.post("/rules", status_code=201)
async def add_rule(body: RuleBody, request: Request) -> None:
    await rules_of(request).save(_saved(uuid4(), body), None)
    await request.app.state.access.note("rule_changed", reason=f"new: {body.name.en}")


@router.put("/rules/{rule_id}", status_code=204)
async def change_rule(rule_id: UUID, body: ChangedRule, request: Request) -> None:
    """Stores that are online are looked at again within a minute."""
    if not await rules_of(request).save(_saved(rule_id, body), body.revision):
        raise AppError(
            409, "rule_changed", "This rule changed in the meantime.", "Look at it again."
        )
    await request.app.state.access.note("rule_changed", reason=body.name.en)


class Trial(Strict):
    text: Annotated[str, StringConstraints(max_length=2000)]


@router.post("/rules/try")
async def try_rules(body: Trial, request: Request) -> list[Record]:
    """What the rules would say about a text. Nothing is saved."""
    finds = checking.look(body.text, await rules_of(request).all())
    return [{"rule": f.rule["name"]["en"], "clear": f.clear, "found": f.words} for f in finds]


@router.get("/reviews")
async def reviews(request: Request) -> list[Record]:
    return await rules_of(request).waiting()


class Verdict(Strict):
    decision: Literal["allowed", "refused"]
    answer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""

    @model_validator(mode="after")
    def no_without_a_reason(self) -> Self:
        if self.decision == "refused" and len(self.answer) < 3:
            raise ValueError("Write a reason. The owner reads it.")
        return self


@router.post("/reviews/{review_id}", status_code=204)
async def decide_review(review_id: UUID, body: Verdict, request: Request) -> None:
    data = rules_of(request)
    review = await data.decide(review_id, body.decision, body.answer)
    if review is None:
        raise AppError(
            409, "decided_already", "This was decided in the meantime.", "Look at the list again."
        )
    # A product appears or disappears at once.
    await checking.check_products(data.store(review["on_store"]))
    owner = await data_of(request).owner_of(review["on_store"])
    await request.app.state.access.note(
        "review_decided", owner, on_store=review["on_store"],
        reason=f"{body.decision}: {body.answer}".rstrip(": "),
    )  # fmt: skip


class Grant(Strict):
    reason: LongReason


class Granted(Strict):
    expires_at: datetime


@router.post("/stores/{store_id}/grant", status_code=201)
async def grant(store_id: UUID, body: Grant, request: Request) -> Granted:
    owner = await _store(request, store_id)
    until = await data_of(request).grant(store_id, body.reason)
    await request.app.state.access.note(
        "private_opened", owner, on_store=store_id, reason=body.reason
    )
    return Granted(expires_at=until)


async def _granted(request: Request, store_id: UUID) -> None:
    await _store(request, store_id)
    if not await data_of(request).granted(store_id):
        raise AppError(
            403,
            "reason_needed",
            "This is private.",
            "Write down why you need to see it. The owner will see your reason.",
        )


@router.get("/stores/{store_id}/private")
async def private(store_id: UUID, request: Request) -> Record:
    await _granted(request, store_id)
    return await data_of(request).private(store_id)


@router.get("/stores/{store_id}/private/pictures/{image_id}")
async def picture(store_id: UUID, image_id: UUID, request: Request) -> Response:
    await _granted(request, store_id)
    found = await data_of(request).picture(store_id, image_id)
    if found is None:
        raise not_found()
    headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    return Response(found, media_type="image/webp", headers=headers)


class Invitation(Strict):
    email: str = Field(max_length=254)


class LinkKindOnly(Strict):
    kind: Literal["password", "confirm"]


class MadeLink(Strict):
    link: str  # shown once. Only its fingerprint is saved.


def _refused(problem: Refused) -> AppError:
    return AppError(409, "not_possible", str(problem), "Check the address.")


@router.post("/invitations", status_code=201)
async def invitation(body: Invitation, request: Request) -> MadeLink:
    try:
        made = await invite(request.app.state.access, request.app.state.settings, body.email)
    except Refused as problem:
        raise _refused(problem) from None
    return MadeLink(link=made)


@router.post("/accounts/{account_id}/link", status_code=201)
async def account_link(account_id: UUID, body: LinkKindOnly, request: Request) -> MadeLink:
    found = await _account(request, account_id)
    made = await link(
        request.app.state.access, request.app.state.settings, found["email"], body.kind
    )
    return MadeLink(link=made)


class Everybody(Strict):
    limits: Limits | None = None
    sign_up: Literal["closed", "open"] | None = None


def _sign_up(request: Request) -> SignUpData:
    found: SignUpData = request.app.state.sign_up
    return found


async def _settings(request: Request) -> Record:
    own = await data_of(request).normal_limits()
    state = await _sign_up(request).state()
    return {"limits": {**NORMAL, **own}, **state}


@router.get("/settings")
async def read_settings(request: Request) -> Record:
    return await _settings(request)


@router.put("/settings")
async def save_settings(body: Everybody, request: Request) -> Record:
    if body.sign_up == "open":
        await _need_messages(request)
    note = request.app.state.access.note
    if body.limits:
        await data_of(request).set_normal_limits(body.limits.given())
        await note("limits_changed")
    if body.sign_up:
        await _sign_up(request).switch(body.sign_up)
        await note("sign_up_changed", reason=body.sign_up)
    return await _settings(request)


async def _need_messages(request: Request) -> None:
    """Everybody finishes with a link from a message, so without messages nobody could."""
    settings: Settings = request.app.state.settings
    parts = await look(settings, request.app.state.mongo, datetime.now(UTC))
    if settings.mail_provider == "off" or {"mail", "mail_setting"} & set(parts):
        raise AppError(
            409,
            "mail_needed",
            "Sign-up needs an email service that works.",
            "Set one up first. Until then, invite people.",
            work_saved=True,
        )


@router.get("/log")
async def log(request: Request, page: Annotated[int, Field(ge=1, le=10_000)] = 1) -> Record:
    """What was done. Nothing here can change or delete it."""
    return await data_of(request).log(page)


class Leak(Strict):
    what: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]


class Note(Strict):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


@router.get("/leaks")
async def leaks(request: Request) -> list[Record]:
    return await data_of(request).leaks()


@router.post("/leaks", status_code=201)
async def add_leak(body: Leak, request: Request) -> None:
    await request.app.state.trust.add_leak(body.what)
    await request.app.state.access.note("leak_recorded")


@router.post("/leaks/{leak_id}/notes", status_code=201)
async def add_note(leak_id: UUID, body: Note, request: Request) -> None:
    if not await data_of(request).note_on_leak(leak_id, body.text):
        raise not_found()


router.include_router(plan_router)
router.include_router(mail_router)
router.include_router(credit_router)
router.include_router(server_router)
router.include_router(traffic_router)
router.include_router(searching_router)
