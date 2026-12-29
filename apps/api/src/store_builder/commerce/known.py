"""What an owner has said already, for filling in other fields (009, FR-805 to FR-807).

These are only suggestions: nothing is saved before the owner saves the page. Nothing is made up,
and nothing comes from anybody else. It is only for owners, and never for helpers.
"""

from collections.abc import Iterable
from uuid import UUID

from store_builder.agents.schemas import Strict
from store_builder.commerce.brand import latest_brand
from store_builder.commerce.selling import ways
from store_builder.core.database import AccountData, Record, StoreData
from store_builder.workspaces.numbers import phone_number

LONGEST_AREA = 60  # the same as in selling.py


class ForSelling(Strict):
    number: str | None = None  # that can receive money
    receiver: str | None = None
    area: str | None = None  # where to deliver first
    returns: str | None = None


class ForContact(Strict):
    name: str = ""
    email: str
    phone: str = ""


def _methods(selling: Iterable[Record]) -> list[Record]:
    return [method for one in selling for method in one.get("methods", [])]


def _receiver(selling: Iterable[Record]) -> str | None:
    """From the first way to pay that has one. Cash has none."""
    return next((one["name"] for one in _methods(selling) if one.get("name")), None)


def _number(selling: Iterable[Record]) -> str | None:
    """Only of mobile money. The number of a bank account is never a phone."""
    mobile = (one for one in _methods(selling) if one["kind"] == "mobile")
    return next((one["number"] for one in mobile if one.get("number")), None)


async def for_selling(store: StoreData, accounts: AccountData, owner_id: UUID) -> ForSelling:
    mine, about = await ways(store), await store.about()
    others = await accounts.other_stores(owner_id, store.store_id)
    selling = [mine, *(one["selling"] for one in others)]
    phones = [(one.get("contact") or {}).get("phone") for one in [about, *others]]
    brief = await store.find_one("briefs", {}) or {}
    area = ((brief.get("summary") or {}).get("commerce") or {}).get("delivery_area", "")
    said = mine["areas"] or mine["collect"]["on"] or len(area) > LONGEST_AREA
    texts = (one.get("returns") for one in selling[1:])
    return ForSelling(
        number=_number(selling) or next((one for one in phones if one), None),
        # Never the name in the contact: that can be a business, and here a person is meant.
        receiver=_receiver(selling),
        area=None if said else area or None,
        returns=None if mine["returns"] else next((text for text in texts if text), None),
    )


async def for_contact(
    store: StoreData, accounts: AccountData, owner_id: UUID, email: str
) -> ForContact:
    others = await accounts.other_stores(owner_id, store.store_id)
    contacts = [one["contact"] for one in others if one.get("contact")]
    brand = await latest_brand(store)
    numbers = [_number([await ways(store)]), *(one.get("phone") for one in contacts)]
    return ForContact(
        name=brand["name"] if brand else "",
        email=contacts[0]["email"] if contacts else email,
        phone=next((phone for one in numbers if one and (phone := _whole(one))), ""),
    )


def _whole(number: str) -> str:
    """With the number of its country, or nothing. That is never guessed."""
    try:
        return phone_number(number)
    except ValueError:
        return ""
