"""Asks for a message to an owner."""

from uuid import UUID

from fastapi import Request

from store_builder.core.config import Settings
from store_builder.core.database import AccessData


def mail_works(request: Request) -> bool:
    settings: Settings = request.app.state.settings
    return settings.mail_provider != "off"


async def tell(
    request: Request,
    kind: str,
    email: str,
    user_id: UUID | None = None,
    on_store: UUID | None = None,
) -> None:
    """Nothing is kept while there is no mail service, because nobody would send it."""
    if mail_works(request):
        access: AccessData = request.app.state.access
        await access.tell(kind, email, user_id, on_store)
