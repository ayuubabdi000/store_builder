"""Code corrects what small models get wrong in a plan, and says so."""

import pytest

from store_builder.agents.business import COUNTS_CHANGED, Reply, fit_counts


@pytest.mark.parametrize(
    ("asked", "fitted"),
    [
        ([4, 2, 3], [4, 2, 3]),
        ([4, 4, 4, 4], [3, 3, 3, 3]),
        ([100, 1], [11, 1]),
        ([1, 2], [3, 3]),
        ([12, 12, 12, 12, 12, 12], [2, 2, 2, 2, 2, 2]),
    ],
)
def test_counts_are_fitted(asked: list[int], fitted: list[int]) -> None:
    assert fit_counts(asked) == fitted


@pytest.mark.parametrize(
    ("asked", "fewest", "most", "fitted"),
    [
        ([1], 1, 12, [1]),
        ([4, 3], 1, 1, [1]),  # one product has one category
        ([4, 3, 2], 3, 3, [1, 1, 1]),
        ([1, 1], 9, 9, [5, 4]),
        ([2], 2, 12, [2]),  # an owner who has planned 2 keeps them
    ],
)
def test_the_number_of_the_owner_counts(
    asked: list[int], fewest: int, most: int, fitted: list[int]
) -> None:
    assert fit_counts(asked, fewest, most) == fitted


def test_a_plan_that_is_too_long_is_shortened_and_the_owner_is_told() -> None:
    category = {
        "count": 4,
        "price_low": 8,
        "price_high": 40,
        "features": [f"feature {n}" for n in range(9)],
        "search_terms": ["shirt"] * 9,
    }
    reply = Reply.model_validate(
        {
            "customers": "Young people",
            "market": "Somalia",
            "language": "English",
            "positioning": "Modern",
            "delivery_area": "Somalia",
            "categories": [{"name": f"Category {n}", **category} for n in range(12)],
        }
    )
    assert reply.draft
    assert [c.count for c in reply.draft.categories] == [2] * 6
    assert len(reply.draft.categories[0].features) == 6
    assert reply.draft.assumptions == [COUNTS_CHANGED]
