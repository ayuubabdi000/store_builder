"""Who is behind a store, and how shoppers reach them (FR-323, FR-340)."""

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BeforeValidator, EmailStr, Field

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import User
from store_builder.commerce.known import ForContact, for_contact
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, LeavingData, Record, StoreData, TrustData
from store_builder.core.errors import AppError
from store_builder.sandbox.provider import MOST_SHOPS
from store_builder.workspaces.access import Workspace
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
    suggested: ForContact  # what the owner has said elsewhere. Nobody else sees it.


async def _view(data: StoreData, accounts: AccountData, user: User) -> ContactView:
    store = await data.about()
    found = store.get("contact")
    known = {name: found[name] for name in Contact.model_fields} if found else None
    return ContactView(
        contact=Contact(**known) if known else None,
        due=None if known else store.get("contact_due"),
        suggested=await for_contact(data, accounts, user.id, user.email),
    )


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
    """A store that was closed because this was missing opens again."""
    settings: Settings = request.app.state.settings
    trust: TrustData = request.app.state.trust
    leaving: LeavingData = request.app.state.leaving
    real = (workspace.record["store"].get("real") or {}).get("state")
    if real == "given" and not body.phone:
        raise AppError(
            409,
            "phone_needed",
            "Shoppers with real orders must be able to call you.",
            "Keep a phone number, or stop real orders first.",
            work_saved=True,
        )
    contact = body.model_dump()
    contact["whatsapp"] = bool(body.phone) and body.whatsapp
    store_id = workspace.store.store_id
    await trust.set_contact(store_id, {**contact, "updated_at": datetime.now(UTC)})
    places = MOST_SHOPS if settings.deployment_provider == "server" else None
    await leaving.lift_or_wait(store_id, "contact", places)
    return await _view(workspace.store, accounts, user)
