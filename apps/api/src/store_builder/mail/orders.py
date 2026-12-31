"""Messages to shoppers, one for each step of a real order (005, FR-425).

The address and the private link are read from the order at the moment of sending, so that neither
is ever kept anywhere else. A shopper whose details were deleted gets nothing any more.
"""

from urllib.parse import urlsplit

from store_builder.core.config import Settings
from store_builder.core.database import Language, Record
from store_builder.mail.base import Letter
from store_builder.mail.frames import (
    CARD,
    INK,
    OURS,
    Brand,
    Leads,
    Lists,
    Part,
    Quotes,
    Says,
    look,
    plain,
)
from store_builder.shopping.forms import next_words
from store_builder.shopping.links import address_of
from store_builder.shopping.looks import TIMES, money
from store_builder.shopping.receipt import WORDS as RECEIPT
from store_builder.shopping.receipt import facts_of, sums_of
from store_builder.shopping.words import WORDS

LOGO = "/-/logo.png"  # answered by shopping/pages.py
DARK_PLATE = INK


THROUGH: dict[Language, str] = {
    "en": "{store} through Store Builder",
    "so": "{store}, Store Builder",
}


def shop_address(settings: Settings, public_name: str) -> str:
    shops = urlsplit(settings.shops_origin)
    return f"{shops.scheme}://{public_name}.{shops.netloc}"


def brand_of(settings: Settings, found: Record) -> Brand:
    """The store's name, main color, and logo, as shoppers know them."""
    name, colors = found["name"], found.get("colors") or {}
    if not found.get("logo_tone"):
        return Brand(name, colors.get("primary", OURS))
    address = shop_address(settings, found["public_name"]) + LOGO
    # A light logo could not be seen on white.
    behind = DARK_PLATE if found["logo_tone"] == "light" else CARD
    return Brand(name, colors.get("primary", OURS), address, behind)


def _receipt(receipt: Record, language: Language) -> list[Part]:
    """The same names and numbers as on its page."""
    words, currency = RECEIPT[language], receipt["currency"]
    lines = [
        (
            f"{one['quantity']} {TIMES} {one['name']}"
            + (f" ({one['label']})" if one["label"] else ""),
            money(one["total_minor"], currency),
        )
        for one in receipt["lines"]
    ]
    others, total = sums_of(receipt, language)
    title = words[receipt["kind"]].format(number=receipt["number"])
    return [Lists(title, facts_of(receipt, language)), Lists("", [*lines, *others], total)]


def order_letter(settings: Settings, found: Record, step: str) -> Letter:
    """`found` has the order, and what shoppers know of its store."""
    order, name, language = found["order"], found["name"], found["order"]["language"]
    words = WORDS[language]
    # The order may have gone on since. Then the page behind the link says what to do now.
    title, text = next_words({**order, "step": step}, words, order["currency"])
    entry = next(one for one in reversed(order["steps"]) if one["step"] == step)
    number = words["order"].format(number=order["number"])
    address = address_of(settings, found["public_name"], order["store_id"], order["_id"])
    parts: list[Part] = [Says(words["hello"]), Says(f"{number}: {title}.")]
    if order["step"] == step and text:
        parts.append(Says(text.strip()))
    if entry["note"]:
        parts.append(Quotes(entry["note"]))
    for receipt in found.get("receipts", []):
        if receipt["at"] == entry["at"]:  # made in the same moment as its step
            parts += _receipt(receipt, language)
    parts += [Leads(words["look"], address), Says(words["secret"])]
    subject = f"{name}: {number}. {title}"
    sender = THROUGH[language].format(store=name)
    return Letter(
        order["customer_email"],
        subject,
        f"{plain(parts)}\n{name}\n",
        look(parts, brand_of(settings, found), language, subject, sender),
        sender=sender,
        answers_to=found.get("contact", ""),
    )
