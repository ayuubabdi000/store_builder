"""An answer that follows the form we send must pass our own check of its shape.

The form for plans once had another shape than the instructions. Services that hold themselves to
the form then gave good plans, and all of them were refused.
"""

import json
import re
from typing import Any

import pytest
from pydantic import BaseModel

from store_builder.agents import brand, business, product, review, store_builder_agent
from store_builder.agents.business import Reply, answer_form
from tests.fakes.coding_model import BRAND, PLAN

FORMS: list[tuple[str, dict[str, Any], str]] = [
    ("business", answer_form(False), business.INSTRUCTIONS),
    ("business, may ask", answer_form(True), business.INSTRUCTIONS),
    ("brand", brand.Draft.model_json_schema(), brand.INSTRUCTIONS),
    ("words", product.Searches.model_json_schema(), product.WORDS),
    ("pick", product.Picks.model_json_schema(), product.PICK),
    ("write", product.Texts.model_json_schema(), product.WRITE),
    ("samples", product.Samples.model_json_schema(), product.SAMPLES),
    ("review", review.Opinion.model_json_schema(), review.INSTRUCTIONS),
    ("arrange", store_builder_agent.Arrangement.model_json_schema(),
     store_builder_agent.INSTRUCTIONS),
]  # fmt: skip


def example_in(instructions: str) -> dict[str, Any]:
    """The first complete JSON object that the instructions show."""
    found: dict[str, Any]
    for start in (one.start() for one in re.finditer(r'\{"', instructions)):
        try:
            found, _ = json.JSONDecoder().raw_decode(instructions[start:])
        except json.JSONDecodeError:
            continue
        return found
    raise AssertionError("the instructions show no answer")


@pytest.mark.parametrize(("name", "form", "instructions"), FORMS, ids=[one[0] for one in FORMS])
def test_the_form_has_the_fields_of_the_instructions(
    name: str, form: dict[str, Any], instructions: str
) -> None:
    shown = set(example_in(instructions))
    assert shown == set(form["properties"]), name
    assert set(form.get("required", [])) <= shown


def test_a_plan_is_read_with_and_without_a_box() -> None:
    boxed = {"questions": [], "concerns": ["Weapons"], "draft": PLAN}
    for answer in (PLAN, boxed):
        reply = Reply.model_validate_json(json.dumps(answer))
        assert reply.draft and reply.draft.categories[0].name == "Candles"
    assert Reply.model_validate_json(json.dumps(boxed)).concerns == ["Weapons"]
    # Only a question, as the instructions allow it.
    asked = Reply.model_validate_json('{"questions": ["What do you sell?"], "draft": null}')
    assert asked.draft is None and asked.questions == ["What do you sell?"]


def test_a_brand_in_the_form_is_a_brand() -> None:
    kind: type[BaseModel] = brand.Draft
    assert kind.model_validate_json(json.dumps(BRAND))
