"""What the operator does until there are pages for it (FR-307, FR-326). Run it where the API runs:

python -m store_builder.operator.command invite somebody@example.com
python -m store_builder.operator.command link somebody@example.com password
python -m store_builder.operator.command link somebody@example.com confirm
python -m store_builder.operator.command address old@example.com new@example.com
python -m store_builder.operator.command second-step-off somebody@example.com "Why"
python -m store_builder.operator.command reports
python -m store_builder.operator.command keep the-stores-address
python -m store_builder.operator.command block the-stores-address
python -m store_builder.operator.command unblock the-stores-address
python -m store_builder.operator.command people the-stores-address (or: all)
python -m store_builder.operator.command sign-everybody-out
python -m store_builder.operator.command secret (makes the secret for your authenticator app)
python -m store_builder.operator.command leak "What happened, in a few words"
python -m store_builder.operator.command gone the-number (after a restore on a new server)

Hand the link over personally, after making sure who it is. Whoever has it can use it, once.
"""

import asyncio
import sys
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

from pydantic import EmailStr, TypeAdapter, ValidationError

from store_builder.accounts.links import make_link
from store_builder.core.config import Settings, get_settings
from store_builder.core.database import (
    AccessData,
    AccountData,
    LeavingData,
    LinkKind,
    Record,
    TrustData,
    connect,
)
from store_builder.operator.proof import new_secret
from store_builder.sandbox.provider import MOST_SHOPS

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
    if await access.user({"email": wanted, "waiting": {"$ne": True}}):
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
    needed: LinkKind = "join" if kind == "confirm" and user.get("waiting") else kind
    made = await make_link(access, settings.workspace_origin, needed, user["email"], user["_id"])
    await access.note("link_made", user["_id"])
    return made


async def address(access: AccessData, settings: Settings, old: str, new: str) -> str:
    user = await _account(access, old)
    wanted = await _free(access, new)
    made = await make_link(access, settings.workspace_origin, "new_email", wanted, user["_id"])
    await access.note("link_made", user["_id"])
    return made


async def second_step_off(access: AccessData, accounts: AccountData, email: str, why: str) -> str:
    """Also the way back in for the operator, for example after a new ACCOUNT_SECRET."""
    user = await _account(access, email)
    if not await accounts.end_second_step(user["_id"]):
        raise Refused("The second step is not on.")
    await access.note("second_step_removed", user["_id"], reason=why)
    return "It is off. Tell the person to switch it on again."


async def _store(trust: TrustData, name: str) -> UUID:
    """Takes the first part of the address, or the whole of it."""
    plain = name.strip().lower().removeprefix("https://").partition(".")[0]
    found = await trust.store_named(plain)
    if found is None:
        raise Refused("There is no store with this address.")
    return found


async def reports(trust: TrustData) -> str:
    parts = []
    for name, found in await trust.new_reports():
        parts.append(f"{name}: {len(found)} report{'s' if len(found) > 1 else ''}")
        for one in found:
            who = one.get("email", "without an address")
            # Printed in a terminal, where strange signs could do harm.
            text = "".join(c if c.isprintable() else " " for c in one["text"])
            parts.append(f"  {one['created_at']:%Y-%m-%d %H:%M} {one['reason']}, {who}: {text}")
    return "\n".join(parts) or "There are no new reports."


async def keep(trust: TrustData, name: str) -> str:
    await trust.decide(await _store(trust, name), "kept")
    return "Its new reports are done. The store stays online."


async def block(trust: TrustData, name: str) -> str:
    await trust.block(await _store(trust, name))
    return "The store is offline, and only you can lift that."


async def unblock(trust: TrustData, name: str) -> str:
    await trust.unblock(await _store(trust, name), MOST_SHOPS)
    return "The block is lifted."


async def people(trust: TrustData, name: str) -> str:
    """Everybody whose data could be affected, for the first hours after a leak."""
    found = await trust.people(None if name == "all" else await _store(trust, name))
    return "\n".join([*found, f"{len(found)} people"])


async def gone(leaving: LeavingData, number: str) -> str:
    """A store that was deleted at once, and that an older backup has brought back (013, R8)."""
    try:
        store_id = UUID(number.strip())
    except ValueError:
        raise Refused("That is not the number of a store. Copy it from the email.") from None
    if await leaving.gone(store_id, datetime.now(UTC)):
        return "The store was here again. Now it is deleted."
    return "The store is not here. Nothing was needed."


async def main(words: list[str]) -> str:
    if words == ["secret"]:
        return f"OPERATOR_SECRET={new_secret()}"
    settings = get_settings()
    client = connect(settings.mongodb_uri.get_secret_value())
    database = client[settings.mongodb_database]
    access = AccessData(database)
    trust = TrustData(client[settings.mongodb_database])
    try:
        match words:
            case ["invite", email]:
                return await invite(access, settings, email)
            case ["link", email, ("password" | "confirm") as kind]:
                return await link(access, settings, email, cast("Literal['password']", kind))
            case ["address", old, new]:
                return await address(access, settings, old, new)
            case ["second-step-off", email, why]:
                return await second_step_off(access, AccountData(database), email, why)
            case ["reports"]:
                return await reports(trust)
            case ["keep", name]:
                return await keep(trust, name)
            case ["block", name]:
                await access.note("blocked")
                return await block(trust, name)
            case ["unblock", name]:
                await access.note("unblocked")
                return await unblock(trust, name)
            case ["people", name]:
                await access.note("people_listed")
                return await people(trust, name)
            case ["sign-everybody-out"]:
                await access.note("all_signed_out")
                return (
                    f"{await access.end_all_access()} sessions ended. All open links are over too."
                )
            case ["gone", number]:
                return await gone(LeavingData(database), number)
            case ["leak", what]:
                await trust.add_leak(what[:2000])
                return "Recorded, with the time. Now follow docs/leak-plan.md."
        raise SystemExit(__doc__)
    finally:
        await client.close()


if __name__ == "__main__":
    try:
        print(asyncio.run(main(sys.argv[1:])))
    except Refused as problem:
        raise SystemExit(str(problem)) from None
