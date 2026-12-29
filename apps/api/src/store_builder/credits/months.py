"""The credits that a paid plan brings, one entry for each month (008, FR-708)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from store_builder.core.days import add_months


def months_of(
    payment_id: UUID,
    account_id: UUID,
    amount: int,
    count: int,
    start: datetime,
    now: datetime,
    old_amount: int,
) -> list[dict[str, Any]]:
    """`start` is where the paid time begins: now, or the end of what was paid before.

    More credits than until now begin at once, although their paid time begins later. Every month is
    counted from `start`, and not from the month before, or January 31 would become the 28th for
    ever.
    """
    if amount <= 0:
        return []
    found = [
        {
            "_id": f"{payment_id}:{number}",
            "account_id": account_id,
            "amount": amount,
            "begins": add_months(start, number),
            "ends": add_months(start, number + 1),
            "opened": False,
        }
        for number in range(count)
    ]
    if start < now or amount > old_amount:
        found[0]["begins"] = now
    return found


def rest_of(account_id: UUID, amount: int, day: datetime, until: datetime) -> list[dict[str, Any]]:
    """For a plan that was paid before credits began: from that day to the end of the paid time.

    The last part of a month brings the credits of a whole one.
    """
    found: list[dict[str, Any]] = []
    while (begins := add_months(day, len(found))) < until:
        found.append(
            {
                "_id": f"before:{account_id}:{len(found)}",
                "account_id": account_id,
                "amount": amount,
                "begins": begins,
                "ends": min(add_months(day, len(found) + 1), until),
                "opened": False,
            }
        )
    return found
