"""Signed proof that somebody may see one preview (FR-031).

A "link" is for opening the preview once, within a minute. A "view" is what the browser then
keeps. Both name the owner's session, so signing out ends them.
"""

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ValidationError

Kind = Literal["link", "view"]
LASTS: dict[Kind, int] = {"link": 60, "view": 30 * 60}  # seconds


class Pass(BaseModel):
    kind: Kind
    id: UUID
    version_id: UUID
    workspace_id: UUID
    user_id: UUID
    session: str
    expires: float


@dataclass(frozen=True)
class Signer:
    secret: str

    def _seal(self, content: bytes) -> bytes:
        return base64.urlsafe_b64encode(hmac.digest(self.secret.encode(), content, hashlib.sha256))

    def issue(
        self, kind: Kind, *, version_id: UUID, workspace_id: UUID, user_id: UUID, session: str
    ) -> str:
        made = Pass(
            kind=kind,
            id=uuid4(),
            version_id=version_id,
            workspace_id=workspace_id,
            user_id=user_id,
            session=session,
            expires=time.time() + LASTS[kind],
        )
        content = base64.urlsafe_b64encode(made.model_dump_json().encode())
        return (content + b"." + self._seal(content)).decode()

    def read(self, kind: Kind, text: str) -> Pass | None:
        """The pass, or None if it is changed, expired, or of the other kind."""
        content, _, seal = text.encode(errors="replace").partition(b".")
        if not hmac.compare_digest(seal, self._seal(content)):
            return None
        try:
            found = Pass.model_validate_json(base64.urlsafe_b64decode(content))
        except (ValueError, ValidationError):
            return None
        return found if found.kind == kind and found.expires > time.time() else None
