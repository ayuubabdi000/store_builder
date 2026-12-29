"""What a shopper types to order, and what is wrong with it (FR-407, FR-408).

There is no field for a card, a PIN, or a code. Whatever else is sent, such as a price, is ignored.
"""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from pydantic import EmailStr, TypeAdapter, ValidationError

from store_builder.commerce.carts import CartView
from store_builder.commerce.orders import Buyer
from store_builder.core.database import Language, Record
from store_builder.shopping.looks import money
from store_builder.workspaces.numbers import phone_number
from store_builder.workspaces.text import clean_line, clean_text

_EMAIL = TypeAdapter(EmailStr)
FIELDS = ("name", "phone", "way", "address", "email", "pay", "company", "tax_number")
COLLECT = "collect"


@dataclass
class Details:
    given: dict[str, str] = field(default_factory=dict)  # as typed, to show it again
    problems: dict[str, str] = field(default_factory=dict)  # by field, in the shopper's language
    phone: str = ""
    delivery: Record = field(default_factory=dict)
    payment: Record = field(default_factory=dict)

    def total(self, cart: CartView) -> int:
        return cart.total_minor + int(self.delivery["price_minor"])

    def agreed(self, cart: CartView) -> str:
        """Names exactly what the shopper saw: products, prices, delivery, and whom they pay."""
        seen = [cart.price_check, self.delivery, self.payment, self.total(cart)]
        return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()

    def buyer(self, language: Language, selling: Record) -> Buyer:
        collects = self.delivery["kind"] == COLLECT
        company = self.given["company"]
        return Buyer(
            name=self.given["name"],
            phone=self.phone,
            email=self.given["email"].lower(),
            address="" if collects else self.given["address"],
            delivery=self.delivery,
            payment=self.payment,
            language=language,
            pay_hours=selling["pay_hours"],
            return_days=selling["return_days"],
            company={"name": company, "number": self.given["tax_number"]} if company else None,
        )


def _delivery(way: str, selling: Record) -> Record | None:
    """A copy, so that a later change of the store does not change the order."""
    collect = selling["collect"]
    if way == COLLECT and collect["on"]:
        return {
            "kind": COLLECT,
            "name": collect["place"],
            "price_minor": 0,
            "time": collect["time"],
        }
    for area in selling["areas"]:
        if str(area["id"]) == way:
            return {"kind": "area", **{key: area[key] for key in ("name", "price_minor", "time")}}
    return None


def _payment(pay: str, selling: Record) -> tuple[Record, int | None] | None:
    """A copy, and the highest sum in cash."""
    for one in selling["methods"]:
        if one["on"] and str(one["id"]) == pay:
            kept = {key: one[key] for key in ("kind", "service", "number", "name") if key in one}
            return kept, one.get("highest_minor")
    return None


def read_details(
    form: dict[str, str], selling: Record, cart: CartView, words: dict[str, Any]
) -> Details:
    given = {key: clean_line(form.get(key, "")) for key in FIELDS}
    given["address"] = clean_text(form.get("address", ""))
    found = Details(given)
    wrong = found.problems
    if not 1 <= len(given["name"]) <= 80:
        wrong["name"] = words["bad_name"]
    try:
        found.phone = phone_number(given["phone"])
    except ValueError:
        found.phone = ""
    if not found.phone:
        wrong["phone"] = words["bad_phone"]
    if delivery := _delivery(given["way"], selling):
        found.delivery = delivery
        if delivery["kind"] == "area" and not 1 <= len(given["address"]) <= 300:
            wrong["address"] = words["bad_address"]
    else:
        wrong["way"] = words["bad_way"]
    if payment := _payment(given["pay"], selling):
        found.payment, highest = payment
        if delivery and highest is not None and found.total(cart) > highest:
            wrong["pay"] = words["too_much"].format(price=money(highest, cart.currency))
    else:
        wrong["pay"] = words["bad_pay"]
    if (
        len(given["company"]) > 120
        or len(given["tax_number"]) > 40
        or (given["tax_number"] and not given["company"])
    ):
        wrong["company"] = words["bad_company"]
    if given["email"]:
        try:
            _EMAIL.validate_python(given["email"])
        except ValidationError:
            wrong["email"] = words["bad_email"]
        if len(given["email"]) > 254:
            wrong["email"] = words["bad_email"]
    return found
