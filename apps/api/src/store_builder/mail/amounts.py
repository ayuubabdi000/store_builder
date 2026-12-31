"""How urgent a message must be to go out now (013, FR-1204, FR-1238). It only calculates."""

from collections.abc import Iterable
from dataclasses import dataclass

from store_builder.mail.kinds import NEWS

RESERVE = 20  # percent of an hour and of a day, only for the first rank


@dataclass(frozen=True)
class Amount:
    limit: int
    left: int


def least(*amounts: Amount | None) -> Amount | None:
    """The one of which less is left. Ours and the service's can differ."""
    there = [one for one in amounts if one is not None]
    return min(there, key=lambda one: one.left) if there else None


def highest_rank(short: Iterable[Amount | None], month: Amount | None) -> int:
    """`short` are the hour and the day. 0: nothing may go. 4: everything may."""
    rank = NEWS
    for one in (*short, month):
        if one is not None and one.left <= 0:
            return 0
    for one in short:
        if one is None:
            continue
        if one.left * 100 <= one.limit * RESERVE:
            return 1
        if one.left * 2 <= one.limit:  # newsletters never use more than half
            rank = NEWS - 1
    # Of a month, as much is kept as of one of its days.
    if month is not None and month.left * 100 * 30 <= month.limit * RESERVE:
        return 1
    return rank
