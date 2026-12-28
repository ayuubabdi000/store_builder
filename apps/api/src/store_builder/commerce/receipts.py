"""Receipts of real orders (006, FR-512 to FR-515).

A receipt is made in the same moment in which the money is confirmed, and never changes. Money that
went back gets its own paper. No paper has a private name, a phone number, or an address of a
shopper. Store Builder only writes down what the owner has confirmed. It never touches the money.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from store_builder.agents.schemas import Strict
from store_builder.commerce.sums import Item, Sums, Taxed, tax_inside, taxes
from store_builder.core.database import Numbered, Record, StoreData


class ReceiptTax(Strict):
    rate: int  # hundredths of a percent
    amount_minor: int  # with the tax
    tax_minor: int


class ReceiptView(Strict):
    number: int
    kind: Literal["paid", "back"]
    order_number: int
    of: int | None
    at: datetime
    currency: str
    total_minor: int
    taxes: list[ReceiptTax]
    company: str | None
    address: str  # of the page that prints well


def view(receipt: Record, address: str) -> ReceiptView:
    same = ("number", "kind", "order_number", "at", "currency", "total_minor")
    return ReceiptView(
        **{name: receipt[name] for name in same},
        of=receipt.get("of"),
        taxes=[ReceiptTax(**one) for one in receipt["taxes"]],
        company=(receipt.get("company") or {}).get("name"),
        address=address,
    )


def _saved(found: Sequence[Taxed]) -> list[Record]:
    return [{"rate": o.rate, "amount_minor": o.amount, "tax_minor": o.tax} for o in found]


def _seller(about: Record, selling: Record) -> Record:
    tax = selling.get("tax") or {}
    return {
        "name": (about.get("contact") or {}).get("name", ""),
        "address": tax.get("address", ""),
        "number": tax.get("number", ""),
    }


def receipt_of(
    order: Record, arrived: int, about: Record, selling: Record, now: datetime
) -> Numbered:
    """The paper for an order whose money was confirmed just now."""
    items = [
        Item(one["unit_price_minor"], one["quantity"], one.get("tax_free", False))
        for one in order["items"]
    ]
    discount, delivery = order.get("discount"), order["delivery"]["price_minor"]
    less = discount["minor"] if discount else 0
    shares = [one.get("discount_minor", 0) for one in order["items"]]
    sums = Sums(order["goods_minor"], less, delivery, order["total_minor"], shares)
    missing = max(0, order["total_minor"] - arrived)
    record: Record = {
        "_id": uuid4(),
        "kind": "paid",
        "order_id": order["_id"],
        "order_number": order["number"],
        "currency": order["currency"],
        "seller": _seller(about, selling),
        "lines": [
            {
                "name": one["product_name"],
                "label": one["variant_label"],
                "quantity": one["quantity"],
                "unit_minor": one["unit_price_minor"],
                "total_minor": one["line_total_minor"],
                "tax_free": one.get("tax_free", False),
            }
            for one in order["items"]
        ],
        "discount_minor": less,
        "delivery_minor": delivery,
        "total_minor": order["total_minor"],
        "taxes": _saved(taxes(items, sums, order.get("tax_rate", 0))),
        "paid_with": order["payment"].get("service", ""),
        "at": now,
        **({"code": discount["word"]} if discount else {}),
        **({"company": order["company"]} if "company" in order else {}),
        **({"missing_minor": missing} if missing else {}),
    }
    return Numbered("receipts", record)


def _parts(amount: int, whole: Sequence[Record]) -> list[tuple[int, int]]:
    """What of an amount belongs to each rate, and the tax in it. The first one gets the rest."""
    total = sum(one["amount_minor"] for one in whole)
    amounts = [amount * one["amount_minor"] // total for one in whole]
    amounts[0] += amount - sum(amounts)
    return [(a, tax_inside(a, one["rate"])) for a, one in zip(amounts, whole, strict=True)]


async def money_back(
    store: StoreData, order: Record, returned: int, now: datetime
) -> list[Numbered]:
    """The paper for money that the owner has sent back. `returned` is all of it so far.

    What a shopper had paid too much was never on a receipt, so it needs no paper either.
    """
    papers = await store.find("receipts", {"order_id": order["_id"]}, sort=[("number", 1)])
    first = next((one for one in papers if one["kind"] == "paid"), None)
    if first is None:
        return []
    before = sum(one["total_minor"] for one in papers if one["kind"] == "back")
    too_much = max(0, order["payment"].get("arrived_minor", 0) - first["total_minor"])
    amount = min(returned - too_much, first["total_minor"]) - before
    if amount <= 0:
        return []
    # Counted from the beginning each time, so that all papers together fit to the last cent.
    found: list[Record] = []
    if whole := first["taxes"]:
        after, earlier = _parts(before + amount, whole), _parts(before, whole)
        found = [
            {"rate": one["rate"], "amount_minor": a - b, "tax_minor": t - u}
            for one, (a, t), (b, u) in zip(whole, after, earlier, strict=True)
            if a > b
        ]
    same = ("order_id", "order_number", "currency", "seller", "company", "paid_with")
    record: dict[str, Any] = {
        **{name: first[name] for name in same if name in first},
        "_id": uuid4(),
        "kind": "back",
        "of": first["number"],
        "lines": [],
        "discount_minor": 0,
        "delivery_minor": 0,
        "total_minor": amount,
        "taxes": found,
        "at": now,
    }
    return [Numbered("receipts", record)]
