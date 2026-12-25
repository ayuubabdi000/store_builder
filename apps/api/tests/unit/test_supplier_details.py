"""What suppliers write for wholesale buyers must not reach shoppers.

The examples come from the first real store, on 2026-12-25.
"""

from typing import Any

import pytest

from store_builder.agents.product import Written, without_claims
from store_builder.marketplace.base import Listing
from store_builder.marketplace.catalog import (
    attributes_of,
    materials_note,
    options_of,
    price_notes,
    unsupported_claims,
)


def listing(title: str = "Beeswax candle", facts: Any = (), **changes: Any) -> Listing:
    return Listing.model_validate(
        {
            "marketplace": "alibaba",
            "listing_id": "1",
            "title": title,
            "price_minor": 500,
            "currency": "USD",
            "attributes": [{"name": n, "value": v} for n, v in dict(facts).items()],
            **changes,
        }
    )


def facts_of(**facts: str) -> dict[str, str]:
    found = listing(facts={name.replace("_", " "): value for name, value in facts.items()})
    return {fact["name"]: fact["value"] for fact in attributes_of(found, {})}


def test_details_for_the_trade_are_left_out() -> None:
    kept = facts_of(
        Material="Beeswax",
        Burning_time="Over 60 hours",
        Wick_Quantity="1",
        Business_type="candle making factory",
        Keywords="Wholesale High Quality Beeswax Taper Candles",
        Imported_or_not="No",
        IP_licensed_or_not="No",
        Product_number="White beeswax teawax",
        Printing_Methods="Heat Transfer Printing",
        Package="bulk or box",
        Packing="10x100 pack",
        Occasion="Christmas, Back to School, Diwali",
        Use="Birthdays, Weddings, Other",
        Feature="Eco-Friendly, Natural, Smokeless, clean burn, Non Toxic, Flameless",
        Light_Source="Laser",
    )
    assert kept == {"Material": "Beeswax", "Burning time": "Over 60 hours", "Wick Quantity": "1"}


def test_values_that_say_nothing_or_too_much_are_left_out() -> None:
    kept = facts_of(
        Material="Other",
        Handmade="No",
        Candle_type="Tea light, Other",
        Fabric_Type="100% organic cotton",
        Style="Modern, Non-toxic",
        Theme="Sea, Sky, Sun, Moon, Star, Rain, Snow",
        Volume="1,000 ml",
    )
    assert kept == {
        "Candle type": "Tea light",
        "Fabric Type": "100% cotton",
        "Style": "Modern",
        "Volume": "1,000 ml",
    }


def test_a_choice_must_be_something_to_choose() -> None:
    found = listing(
        options=[
            {"name": "Color", "values": ["Yellow", "Customized Color"]},
            {"name": "Size", "values": ["Contact to Supplier"]},
        ],
        variants=[
            {"choices": ["Yellow", "Contact to Supplier"], "price_minor": 700},
            {"choices": ["Customized Color", "Contact to Supplier"], "price_minor": 900},
        ],
    )
    assert options_of(found, {}) == (
        [{"name": "Color", "values": ["Yellow"]}],
        [{"choices": {"Color": "Yellow"}, "price_minor": 700}],
    )
    only = listing(options=[{"name": "尺码", "values": ["联系客服"]}])
    assert options_of(only, {"联系客服": "Contact supplier"}) == ([], [])


@pytest.mark.parametrize("value", ["Other", "Custom", "As your request", "OEM", "N/A", "定制"])
def test_other_ways_to_say_ask_us(value: str) -> None:
    assert options_of(listing(options=[{"name": "Size", "values": [value]}]), {}) == ([], [])


@pytest.mark.parametrize("value", ["Mother of pearl", "Customs blue", "One size", "No. 5", "Black"])
def test_real_choices_stay(value: str) -> None:
    options, _ = options_of(listing(options=[{"name": "Color", "values": [value]}]), {})
    assert options[0]["values"] == [value]


def test_a_supplier_cannot_prove_health_and_nature_claims() -> None:
    found = listing("Organic smokeless beeswax candle", {"Feature": "Non Toxic, Eco-Friendly"})
    for text, claim in [
        ("Organic candle", "organic"),
        ("A smokeless candle", "smokeless"),
        ("It is non-toxic", "non-toxic"),
        ("An eco-friendly gift", "eco-friendly"),
    ]:
        assert unsupported_claims(text, found) == [claim]
    assert unsupported_claims("A beeswax candle", found) == []
    [fixed] = without_claims(
        [Written(id="p1", name="Organic Beeswax Candle", description="It burns. It is smokeless.")],
        {"p1": found},
    ).products
    assert (fixed.name, fixed.description) == ("Beeswax Candle", "It burns.")


def test_no_is_not_a_proof() -> None:
    assert unsupported_claims("A handmade candle", listing(facts={"Handmade": "No"})) == [
        "handmade"
    ]
    assert unsupported_claims("A handmade candle", listing(facts={"Handmade": "Yes"})) == []


def test_flameless_needs_a_title_that_says_so() -> None:
    feature = {"Feature": "Flameless"}
    assert unsupported_claims("A flameless candle", listing(facts=feature)) == ["flameless"]
    lamp = listing("Flameless LED candle", feature)
    assert unsupported_claims("A flameless candle", lamp) == []


def test_the_owner_hears_about_mixed_materials() -> None:
    wax = {"Material": "Beeswax", "Candle material": "Soy Wax ,Coconut Wax, Palm Wax,Beeswax"}
    note = materials_note("Beeswax candle in a jar", listing(facts=wax))
    assert note and "beeswax, coconut wax, palm wax, soy" in note
    assert materials_note("Candle in a jar", listing(facts=wax)) is None  # nothing is promised
    assert materials_note("Beeswax candle", listing(facts={"Material": "100% Bee Wax"})) is None
    assert materials_note("Beeswax candle", listing(facts={"Jar Material": "Glass"})) is None
    blend = listing("Shirt", {"Fabric": "60% cotton, 40% polyester"})
    assert materials_note("Cotton shirt", blend)
    assert materials_note("Shirt of cotton and polyester", blend) is None


def test_the_owner_hears_about_unusual_prices() -> None:
    notes = price_notes([[4500], [2800], [15000], [3000]], None)
    assert [bool(note) for note in notes] == [False, False, True, False]
    assert notes[2] and "large pack" in notes[2]
    assert price_notes([[100], [900]], None) == [None, None]  # too few to compare
    high = price_notes([[2000, 9000], [2000]], 5000)
    assert high[0] and high[1] is None
