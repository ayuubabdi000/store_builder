"""Ranks of messages, and which may still go out (013, FR-1203, FR-1204, FR-1238)."""

import pytest

from store_builder.mail.amounts import Amount, highest_rank, least
from store_builder.mail.kinds import KINDS
from store_builder.mail.texts import KINDS as WRITTEN


@pytest.mark.parametrize(
    ("left", "rank"),
    [(100, 4), (51, 4), (50, 3), (21, 3), (20, 1), (1, 1), (0, 0), (-3, 0)],
)
def test_a_day(left: int, rank: int) -> None:
    assert highest_rank((None, Amount(100, left)), None) == rank


def test_the_shortest_decides() -> None:
    day = Amount(100, 90)
    assert highest_rank((Amount(10, 2), day), None) == 1  # a new account
    assert highest_rank((Amount(10, 0), day), None) == 0
    assert highest_rank((None, day), Amount(3000, 21)) == 4
    assert highest_rank((None, day), Amount(3000, 20)) == 1  # as much as of one day
    assert highest_rank((None, day), Amount(3000, 0)) == 0
    assert highest_rank((None, None), None) == 4  # no limit


def test_ours_and_theirs() -> None:
    ours, theirs = Amount(100, 80), Amount(20, 5)
    assert least(ours, theirs) == theirs == least(None, theirs) and least(None, None) is None


def test_every_message_has_a_rank() -> None:
    others = {"order_step", "new_order", "new_orders", "stock", "week", "news", "news_confirm"}
    assert set(WRITTEN) | others == set(KINDS)
    assert {one.rank for one in KINDS.values()} <= {1, 2, 3, 4}
    for kind in ("password", "confirm", "deletion_started", "second_removed"):
        assert KINDS[kind].rank == 1 and KINDS[kind].choice is None
    optional = {name for name, one in KINDS.items() if one.choice}
    assert optional >= {"new_order", "new_orders"}  # all others are about the person or their money
