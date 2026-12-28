"""Gives an owner a private address for their store (FR-029, FR-031)."""

from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Request

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser, session_key
from store_builder.core.config import Settings
from store_builder.core.errors import AppError, not_found
from store_builder.previews.links import Signer
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/previews", tags=["previews"])


class Wanted(Strict):
    change_id: UUID | None = None  # a change that is not accepted yet, instead of the store


class PreviewLink(Strict):
    address: str  # works once, within a minute, and only while the owner is signed in


@router.post("", status_code=201)
async def create(
    workspace: Workspace, user: CurrentUser, request: Request, body: Wanted | None = None
) -> PreviewLink:
    version_id = (await workspace.store.about()).get("current_version_id")
    if body and body.change_id:
        # Only a change that passed its checks may be opened.
        ready = {"_id": body.change_id, "status": "ready"}
        if await workspace.store.find_one("change_requests", ready) is None:
            raise not_found()
        version_id = body.change_id
    if version_id is None:
        raise AppError(
            409, "no_store", "There is no store to show yet.", "Create your store first."
        )
    settings: Settings = request.app.state.settings
    link = Signer(settings.preview_signing_secret.get_secret_value()).issue(
        "link",
        version_id=version_id,
        workspace_id=workspace.record["_id"],
        user_id=user.id,
        session=session_key(request).hex(),
    )
    origin = urlsplit(settings.preview_origin)
    # One address for all versions of a store. Each address needs a certificate, and there are only
    # 50 a week, which new stores need too.
    host = f"{workspace.record['_id'].hex}.{origin.netloc}"
    return PreviewLink(address=f"{origin.scheme}://{host}/_open/{link}")
