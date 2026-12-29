"""How much text a job may use at most (008, FR-714)."""

from typing import Any

from store_builder.jobs.services import WORDS, Services


def services(**limits: int) -> Services:
    nothing: Any = None
    return Services(nothing, nothing, nothing, **limits)


def test_each_kind_has_its_own_end() -> None:
    normal = services()
    assert normal.most_text("create_store", design=False) == WORDS == 47_000
    assert normal.most_text("edit_store", design=True) == 250_000
    assert normal.most_text("edit_store", design=False) == 60_000


def test_the_setting_can_only_make_it_less() -> None:
    assert services(usage_limit=5_000).most_text("create_store", design=False) == 5_000
    assert services(usage_limit=90_000).most_text("create_store", design=False) == WORDS
