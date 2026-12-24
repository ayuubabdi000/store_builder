"""Small models often add something around the JSON object."""

import pytest
from pydantic import BaseModel

from store_builder.agents.asking import _read


class Answer(BaseModel):
    ok: bool


@pytest.mark.parametrize(
    "text",
    [
        '{"ok": true}',
        '```json\n{"ok": true}\n```',
        'Here it is: {"ok": true} I hope {this} helps.',
        '{"ok": true}\n{"ok": false}',
        '{"ok": true}}',
    ],
)
def test_the_first_object_counts(text: str) -> None:
    result, problems = _read(text, Answer)
    assert result is not None and result.ok and problems == []


@pytest.mark.parametrize("text", ["no", '{"ok": tr', '{"other": 1}'])
def test_anything_else_is_explained(text: str) -> None:
    result, problems = _read(text, Answer)
    assert result is None and problems
