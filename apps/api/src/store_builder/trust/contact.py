"""Who is behind a store, and how shoppers reach them (FR-323, FR-340)."""

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BeforeValidator, EmailStr, Field, ValidationError

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User
from store_builder.commerce.known import ForContact, for_contact
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, LeavingData, Record, StoreData, TrustData
from store_builder.core.errors import AppError
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.workspaces.access import OwnedWorkspace, Workspace
from store_builder.workspaces.numbers import phone_number
from store_builder.workspaces.text import clean_line

router = APIRouter(prefix="/workspaces/{workspace_id}/contact", tags=["contact"])


def _line(value: Any) -> Any:
    return clean_line(value) if isinstance(value, str) else value


class Contact(Strict):
    name: Annotated[str, BeforeValidator(_line), Field(min_length=2, max_length=80)]
    email: Annotated[EmailStr, Field(max_length=254), AfterValidator(str.lower)]
    phone: Annotated[str, Field(max_length=40), AfterValidator(phone_number)] = ""
    whatsapp: bool = False


class ContactView(Strict):
    contact: Contact | None
    due: datetime | None  # when a store without one goes offline
    automatic: Contact | None  # what publishing makes public, if the owner writes nothing
    suggested: ForContact  # what the owner has said elsewhere. Nobody else sees it.


def _automatic(suggested: ForContact) -> Contact | None:
    """The name and the email address, and never a phone: nobody has said that it is public."""
    try:
        return Contact(name=suggested.name, email=suggested.email)
    except ValidationError:
        return None  # there is no brand yet, or its name is only one letter


async def _view(data: StoreData, accounts: AccountData, user: User) -> ContactView:
    store = await data.about()
    found = store.get("contact")
    known = {name: found[name] for name in Contact.model_fields} if found else None
    suggested = await for_contact(data, accounts, user.id, user.email)
    return ContactView(
        contact=Contact(**known) if known else None,
        due=None if known else store.get("contact_due"),
        automatic=None if known else _automatic(suggested),
        suggested=suggested,
    )


async def write_contact(
    workspace: OwnedWorkspace, accounts: AccountData, user: User, request: Request
) -> None:
    """While publishing. The owner has seen it on the page, and has pressed the button (009, L7)."""
    if workspace.record["store"].get("contact"):
        return
    suggested = await for_contact(workspace.store, accounts, user.id, user.email)
    if (contact := _automatic(suggested)) is None:
        need_contact(workspace.record["store"])
        return
    await keep_contact(contact, workspace.store.store_id, request)


async def keep_contact(contact: Contact, store_id: UUID, request: Request) -> None:
    """A store that was closed because this was missing opens again."""
    settings: Settings = request.app.state.settings
    trust: TrustData = request.app.state.trust
    leaving: LeavingData = request.app.state.leaving
    record = contact.model_dump()
    record["whatsapp"] = bool(contact.phone) and contact.whatsapp
    await trust.set_contact(store_id, {**record, "updated_at": datetime.now(UTC)})
    places = MOST_SHOPS if settings.deployment_provider == "server" else None
    await leaving.lift_or_wait(store_id, "contact", places)


def need_contact(store: Record) -> None:
    if not store.get("contact"):
        raise AppError(
            409,
            "contact_missing",
            "Say first who is behind this store.",
            "Fill in your name and how shoppers can reach you.",
            work_saved=True,
        )


@router.get("")
async def read(workspace: Workspace, user: CurrentUser, accounts: Accounts) -> ContactView:
    return await _view(workspace.store, accounts, user)


@router.put("")
async def save(
    body: Contact, workspace: Workspace, user: CurrentUser, accounts: Accounts, request: Request
) -> ContactView:
    real = (workspace.record["store"].get("real") or {}).get("state")
    if real == "given" and not body.phone:
        raise AppError(
            409,
            "phone_needed",
            "Shoppers with real orders must be able to call you.",
            "Keep a phone number, or stop real orders first.",
            work_saved=True,
        )
    await keep_contact(body, workspace.store.store_id, request)
    return await _view(workspace.store, accounts, user)
