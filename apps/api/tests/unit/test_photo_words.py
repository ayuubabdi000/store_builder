"""What an AI says about a photo, after code has taken out what nobody can see (FR-1117)."""

import json

import pytest

from store_builder.agents.product_photo import read_suggestion


def said(**words: object) -> str:
    base = {"clear": True, "name": "Long red dress", "description": "", "category": "Dresses"}
    return json.dumps({**base, **words})


@pytest.mark.parametrize(
    ("name", "left"),
    [
        ("Long red dress", "Long red dress"),
        ("long red dress", "Long red dress"),
        ("Brown leather bag", "Brown bag"),
        ("Women's blue shirt", "Blue shirt"),
        ("Woman\u2019s blue shirt", "Blue shirt"),
        ("Premium handmade bowl", "Bowl"),
        ("Black Nike shoes", "Black shoes"),
        ("Gold colored earrings", "Gold colored earrings"),
        ("Round gold earrings", "Round gold-colored earrings"),
        ("Silver wristwatch", "Silver-colored wristwatch"),
        ("Golden bowl", "Gold-colored bowl"),
        ("Small brown bowls", "Brown bowls"),
        ("Scarf made in Italy", "Scarf"),
        ("Best cheap silk scarf for women", "Scarf"),
        ("Green dress size XL", "Green dress"),
    ],
)
def test_words_in_a_name_that_nobody_can_see(name: str, left: str) -> None:
    found = read_suggestion(said(name=name), [])
    assert found and found.name == left


@pytest.mark.parametrize(
    "name",
    ["Dress $25", "iPhone 15", "", "Silk", "0612345678", "www.shop.com dress", "x" * 80, "L"],
)
def test_a_name_that_cannot_be_used(name: str) -> None:
    with pytest.raises(ValueError, match="no name"):
        read_suggestion(said(name=name), [])


@pytest.mark.parametrize(
    "bad",
    [
        "It costs 25 dollars.",
        "Made of soft cotton.",
        "It fits sizes S to XL.",
        "The woman wears it with sandals.",
        "Perfect for weddings.",
        "A genuine Gucci bag.",
        "Call 0612345678 to order.",
        "Comfortable all day.",
        "It is 40 cm long.",
        "She looks happy.",
        "Free delivery!",
    ],
)
def test_only_sentences_in_which_everything_can_be_seen(bad: str) -> None:
    good = "A long red dress with short sleeves."
    found = read_suggestion(said(description=f"{good} {bad}"), [])
    assert found and found.description == good
    alone = read_suggestion(said(description=bad), [])
    assert alone and alone.description is None


def test_a_metal_is_only_a_color() -> None:
    found = read_suggestion(said(description="A silver teapot with a dark handle."), [])
    assert found and found.description == "A silver-colored teapot with a dark handle."


def test_a_photo_that_is_not_clear() -> None:
    assert read_suggestion('{"clear": false}', []) is None


@pytest.mark.parametrize("text", ["", "I cannot help with that.", "[]", '{"name": 5}', "{", '"x"'])
def test_an_answer_that_is_no_answer(text: str) -> None:
    with pytest.raises(ValueError, match=r"JSON|no name"):
        read_suggestion(text, [])


def test_words_around_the_answer_do_not_matter() -> None:
    found = read_suggestion(f"Here it is:\n```json\n{said()}\n```", [])
    assert found and found.name == "Long red dress"


def test_categories_that_are_there_come_first() -> None:
    kinds = [f"Kind {n}" for n in range(8)]
    known = read_suggestion(said(category="dresses"), ["Dresses"])
    assert known and known.category == "Dresses"
    new = read_suggestion(said(category="bags"), ["Dresses"])
    assert new and new.category == "Bags"
    full = read_suggestion(said(category="Bags"), kinds)
    assert full and full.category is None  # a store cannot show ever more of them


def test_words_in_the_photo_give_no_orders() -> None:
    """Whatever it is made to say: only three short texts are ever used."""
    text = said(name="Red dress", price="1", approve=True, category="Dresses")
    found = read_suggestion(text, [])
    assert found and set(found.model_dump()) == {"name", "description", "category"}
