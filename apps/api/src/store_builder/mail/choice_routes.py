"""Which emails somebody gets about a store, and switching them off (013, FR-1225, FR-1228)."""

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser, visitor
from store_builder.auth.service import limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import MailChoiceData, Record
from store_builder.core.errors import AppError
from store_builder.mail.kinds import Choice
from store_builder.mail.messages import mail_works
from store_builder.mail.news import is_open
from store_builder.workspaces.access import Workspace
from store_builder.workspaces.allowed import Part

router = APIRouter(prefix="/workspaces/{workspace_id}/emails", tags=["emails"])
stop_router = APIRouter(prefix="/mail", tags=["emails"])
# Helpers are only asked about what they can open.
PARTS: dict[Choice, Part] = {"orders": "orders", "stock": "products", "week": "orders"}


class Wanted(Strict):
    orders: bool
    stock: bool
    week: bool


class ChoicesView(Wanted):
    offered: list[Choice]
    mail: bool  # Store Builder can send emails at all
    newsletters: bool  # the owner may write to readers. For now, nobody may.


class Stop(Strict):
    key: str = Field(pattern=r"^[0-9a-f]{32}$")
    what: Choice


def _data(request: Request) -> MailChoiceData:
    found: MailChoiceData = request.app.state.mail_choices
    return found


def _view(workspace: Workspace, found: Record, request: Request) -> ChoicesView:
    helper = workspace.helper
    offered = [one for one, part in PARTS.items() if helper is None or helper[part]]
    wanted = {name: found[name] for name in Wanted.model_fields}
    settings: Settings = request.app.state.settings
    news = helper is None and is_open(settings, workspace.record["store"])
    return ChoicesView(**wanted, offered=offered, mail=mail_works(request), newsletters=news)


@router.get("")
async def read(workspace: Workspace, user: CurrentUser, request: Request) -> ChoicesView:
    return _view(workspace, await _data(request).of(workspace.store.store_id, user.id), request)


@router.put("")
async def save(
    body: Wanted, workspace: Workspace, user: CurrentUser, request: Request
) -> ChoicesView:
    """Only for this person and this store."""
    store_id = workspace.store.store_id
    await _data(request).choose(store_id, user.id, body.model_dump())
    return _view(workspace, await _data(request).of(store_id, user.id), request)


@stop_router.post("/stop", status_code=204)
async def stop(body: Stop, request: Request, accounts: Accounts) -> None:
    """From an email, without signing in. It can only switch off."""
    await limit_attempts(accounts, ("mail-stop", visitor(request), 30))
    if not await _data(request).stop(body.key, body.what):
        raise AppError(
            410,
            "link_over",
            "This link does not work any more.",
            "Sign in, and choose your emails in the menu of your store.",
        )
