"""The owner's page for an own web address (006, FR-520)."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import Field

from store_builder.accounts.password import Password, confirm_password
from store_builder.agents.schemas import Strict
from store_builder.auth.routes import Accounts, CurrentUser
from store_builder.auth.service import limit_attempts
from store_builder.core.config import Settings
from store_builder.core.database import DomainData, Record
from store_builder.core.errors import AppError
from store_builder.deployments.domains import (
    LABEL,
    Names,
    Unclear,
    after,
    clean_address,
    is_ours,
    look_at,
    new_domain,
    server_places,
)
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/domain", tags=["domain"])


class NewDomain(Password):
    address: str = Field(min_length=1, max_length=300)


class DomainView(Strict):
    offered: bool
    old: str | None  # the address that the store has had from the beginning
    address: str | None = None
    state: Literal["waiting", "works", "lost"] | None = None
    problem: Literal["no_proof", "leads_elsewhere", "leads_nowhere", "taken"] | None = None
    proven: bool = False
    looked_at: datetime | None = None
    record_name: str | None = None  # of the line that proves it
    record_value: str | None = None
    places: list[str] = Field(default_factory=list)  # where the address has to lead


def _parts(request: Request) -> tuple[Settings, DomainData, Names]:
    state = request.app.state
    return state.settings, state.domains, state.names


async def _view(workspace: Workspace, request: Request) -> DomainView:
    settings, _, names = _parts(request)
    about = await workspace.store.about()
    offered = settings.own_addresses == "on"
    domain: Record | None = about.get("domain")
    name = about.get("public_name")
    old = f"{name}.{settings.shops_origin.partition('://')[2]}" if name else None
    if not offered or not domain:
        return DomainView(offered=offered, old=old)
    try:
        places = sorted(await server_places(settings, names))
    except Unclear:
        places = []
    return DomainView(
        offered=True,
        old=old,
        address=domain["address"],
        state=domain["state"],
        problem=domain.get("problem"),
        proven="proven_at" in domain,
        looked_at=domain.get("looked_at"),
        record_name=f"{LABEL}.{domain['address']}",
        record_value=domain["token"],
        places=places,
    )


@router.get("")
async def read(workspace: Workspace, request: Request) -> DomainView:
    return await _view(workspace, request)


@router.put("")
async def connect(
    body: NewDomain, workspace: Workspace, user: CurrentUser, accounts: Accounts, request: Request
) -> DomainView:
    """Nothing changes for shoppers before the proof."""
    settings, data, _ = _parts(request)
    if settings.own_addresses != "on":
        raise AppError(
            409, "not_offered", "Own web addresses are not possible yet.",
            "Your store keeps its present address.", work_saved=True,
        )  # fmt: skip
    if not (await workspace.store.about()).get("public_name"):
        raise AppError(
            409, "publish_first", "Publish your store first.", "Then connect your address."
        )
    await confirm_password(accounts, user, body.password)
    address = clean_address(body.address)
    if address is None or is_ours(settings, address):
        raise AppError(
            422, "invalid_input", "Some details need fixing.", "Write it like honeywick.com.",
            fields={"address": "Write it like honeywick.com."},
        )  # fmt: skip
    old: Record | None = (await workspace.store.about()).get("domain")
    if not old or old["address"] != address:
        await data.save(workspace.store.store_id, old, new_domain(address))
    return await _view(workspace, request)


@router.post("/look")
async def look(workspace: Workspace, request: Request, accounts: Accounts) -> DomainView:
    settings, data, names = _parts(request)
    store = workspace.store
    await limit_attempts(accounts, ("domain", str(store.store_id), 20))
    domain: Record | None = (await store.about()).get("domain")
    if domain and settings.own_addresses == "on":
        try:
            server = await server_places(settings, names)
            found = await look_at(names, domain, server)
        except Unclear:
            raise AppError(
                503, "unclear", "The name service did not answer.", "Try again in a moment."
            ) from None
        await data.save(store.store_id, domain, after(domain, found, datetime.now(UTC)))
    return await _view(workspace, request)


@router.delete("")
async def disconnect(workspace: Workspace, request: Request) -> DomainView:
    """The store works at its old address, as before."""
    _, data, _ = _parts(request)
    store = workspace.store
    await data.save(store.store_id, (await store.about()).get("domain"), None)
    return await _view(workspace, request)
