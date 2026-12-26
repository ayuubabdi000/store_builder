"""Makes links for people whom the operator knows (FR-307). Run it where the API runs:

python -m store_builder.operator.command invite somebody@example.com
python -m store_builder.operator.command link somebody@example.com password
python -m store_builder.operator.command link somebody@example.com confirm
python -m store_builder.operator.command address old@example.com new@example.com

Hand the link over personally, after making sure who it is. Whoever has it can use it, once.
"""

import asyncio
import sys
from typing import Literal, cast

from pydantic import EmailStr, TypeAdapter, ValidationError

from store_builder.accounts.links import make_link
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import AccessData, Record, connect

_EMAIL = TypeAdapter(EmailStr)


class Refused(Exception):
    """The text says what is wrong with the command."""


def _clean(email: str) -> str:
    try:
        return _EMAIL.validate_python(email.strip()).lower()
    except ValidationError:
        raise Refused("That is not an email address.") from None


async def _account(access: AccessData, email: str) -> Record:
    user = await access.user({"email": _clean(email)})
    if user is None:
        raise Refused("There is no account with this address.")
    return user


async def _free(access: AccessData, email: str) -> str:
    wanted = _clean(email)
    if await access.user({"email": wanted}):
        raise Refused("There is an account with this address already.")
    return wanted


async def invite(access: AccessData, settings: Settings, email: str) -> str:
    wanted = await _free(access, email)
    made = await make_link(access, settings.workspace_origin, "invite", wanted)
    await access.note("invited")
    return made


async def link(
    access: AccessData, settings: Settings, email: str, kind: Literal["password", "confirm"]
) -> str:
    user = await _account(access, email)
    made = await make_link(access, settings.workspace_origin, kind, user["email"], user["_id"])
    await access.note("link_made", user["_id"])
    return made


async def address(access: AccessData, settings: Settings, old: str, new: str) -> str:
    user = await _account(access, old)
    wanted = await _free(access, new)
    made = await make_link(access, settings.workspace_origin, "new_email", wanted, user["_id"])
    await access.note("link_made", user["_id"])
    return made


async def main(words: list[str]) -> str:
    settings = get_settings()
    client = connect(settings.mongodb_uri.get_secret_value())
    access = AccessData(client[settings.mongodb_database])
    try:
        match words:
            case ["invite", email]:
                return await invite(access, settings, email)
            case ["link", email, ("password" | "confirm") as kind]:
                return await link(access, settings, email, cast("Literal['password']", kind))
            case ["address", old, new]:
                return await address(access, settings, old, new)
        raise SystemExit(__doc__)
    finally:
        await client.close()


if __name__ == "__main__":
    try:
        print(asyncio.run(main(sys.argv[1:])))
    except Refused as problem:
        raise SystemExit(str(problem)) from None
