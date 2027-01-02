"""Every kind of message: how urgent it is, and whether people can switch it off (013, FR-1203).

1: signing in, safety, and deleting. 2: orders, payments, and plans. 3: what can wait.
4: newsletters.
"""

from dataclasses import dataclass
from typing import Literal

Choice = Literal["orders", "stock", "week"]
NEWS = 4


@dataclass(frozen=True)
class Kind:
    rank: int
    choice: Choice | None = None  # what switches it off. None: nothing does (FR-1228).


FIRST, SECOND, THIRD = Kind(1), Kind(2), Kind(3)
KINDS: dict[str, Kind] = {
    "confirm": FIRST,
    "password": FIRST,
    "new_email": FIRST,
    "password_changed": FIRST,
    "email_changed": FIRST,
    "join": FIRST,
    "known": FIRST,
    "blocked": FIRST,
    "payment_changed": FIRST,  # somebody else could have done it
    "second_on": FIRST,
    "second_off": FIRST,
    "second_spare": FIRST,
    "second_removed": FIRST,
    "deletion_started": FIRST,
    "deletion_withdrawn": FIRST,
    "delete_store": FIRST,
    "store_gone": FIRST,
    "gone_for_operator": SECOND,
    "amount_low": FIRST,  # it comes when only the reserve is left
    "order_step": SECOND,
    "new_order": Kind(2, "orders"),
    "new_orders": Kind(2, "orders"),  # the rest of a busy hour
    "real_decided": SECOND,
    "domain_lost": SECOND,
    "plan_ends": SECOND,
    "plan_late": SECOND,
    "plan_offline": SECOND,
    "plan_stopped": SECOND,
    "plan_confirmed": SECOND,
    "plan_refused": SECOND,
    "credits_confirmed": SECOND,
    "credits_refused": SECOND,
    "credits_30": SECOND,
    "credits_7": SECOND,
    "credits_1": SECOND,
    "room": SECOND,
    "server_busy": SECOND,
    "servers_full": SECOND,
    "store_busy": THIRD,
    "power_asked": THIRD,
    "server_asked": SECOND,
    "server_offer": SECOND,
    "server_given": SECOND,
    "server_ends": SECOND,
    "supplier_changed": THIRD,
    "stock": Kind(3, "stock"),
    "week": Kind(3, "week"),
    "news_confirm": THIRD,
    "news": Kind(NEWS),
}
