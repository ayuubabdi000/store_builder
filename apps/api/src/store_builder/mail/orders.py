"""Messages to shoppers, one for each step of a real order (005, FR-425).

The address and the private link are read from the order at the moment of sending, so that neither
is ever kept anywhere else. A shopper whose details were deleted gets nothing any more.
"""

from store_builder.core.config import Settings
from store_builder.core.database import Record
from store_builder.mail.base import Letter
from store_builder.shopping.forms import next_words
from store_builder.shopping.links import address_of
from store_builder.shopping.words import WORDS


def order_letter(settings: Settings, found: Record, step: str) -> Letter:
    """`found` has the order, and the name and public address of its store."""
    order, name = found["order"], found["name"]
    words = WORDS[order["language"]]
    # The order may have gone on since. Then the page behind the link says what to do now.
    title, text = next_words({**order, "step": step}, words, order["currency"])
    entry = next(one for one in reversed(order["steps"]) if one["step"] == step)
    number = words["order"].format(number=order["number"])
    parts = [
        words["hello"],
        f"{number}: {title}.",
        *([text.strip()] if order["step"] == step and text else []),
        *([f"“{entry['note']}”"] if entry["note"] else []),
        words["look"].format(
            address=address_of(settings, found["public_name"], order["store_id"], order["_id"])
        ),
        words["secret"],
        name,
    ]
    return Letter(order["customer_email"], f"{name}: {number}. {title}", "\n\n".join(parts) + "\n")
