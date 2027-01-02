"""Suggestions from photos: the owner's yes, their words, and what is charged (FR-1116 to 1121)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
import json
from collections.abc import Iterator
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from PIL import Image

from store_builder.core.database import JobQueueData
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.coding import ModelRefused, ModelReply, ModelUnavailable
from tests.crediting import give_plan, left, switch_on
from tests.integration.test_helpers import join
from tests.integration.test_images import code
from tests.integration.test_own_way import NoAi, Own
from tests.integration.test_photo_drafts import drafts, edit, own, post, send
from tests.integration.test_without_a_plan import account_of


class Eyes:
    """An AI that looks. It gives these answers one after the other, and then the usual one."""

    name = "eyes"

    def __init__(self, *answers: Any) -> None:
        self.answers, self.photos, self.told = list(answers), [], []
        self.meanwhile: Any = None

    async def look(self, instructions: str, photo: bytes, told: dict[str, Any]) -> ModelReply:
        self.photos.append(photo)
        self.told.append(told)
        if self.meanwhile:
            await self.meanwhile()
        answer = self.answers.pop(0) if self.answers else {}
        if isinstance(answer, Exception):
            raise answer
        usual = {"clear": True, "name": f"Red dress {'abcdefghij'[len(self.photos) % 10]}",
                 "description": "A long red dress.", "category": "Dresses"}  # fmt: skip
        text = answer if isinstance(answer, str) else json.dumps({**usual, **answer})
        return ModelReply(text, 1_000, 200)


@pytest.fixture(autouse=True)
def seeing(app: FastAPI) -> None:
    app.state.settings.seeing_model_provider = "stand_in"


def share(own: Own, wanted: bool = True) -> None:
    answer = own.client.put(f"{own.path}/own/photos-to-ai", json={"wanted": wanted})
    assert answer.status_code == 204, answer.text


def start(own: Own, photos: int, price: int | None = None) -> Any:
    headers = {} if price is None else {"X-Credits": str(price)}
    path = f"{own.path}/photo-drafts/suggest"
    return own.client.post(path, json={"photos": photos}, headers=headers)


def work(own: Own, eyes: Eyes) -> dict:
    from dataclasses import replace

    services = replace(own.shop.services(NoAi()), seeing=eyes)
    own.client.portal.call(Worker(JobQueueData(own.shop.db), services=services).run_next)
    done: dict = own.client.get(f"{own.path}/jobs").json()[0]
    return done


def test_nothing_is_sent_before_the_owner_says_yes(own: Own) -> None:
    send(own, 1)
    seen = own.read("photo-drafts")
    assert (seen["can_suggest"], seen["photos_to_ai"], seen["to_look_at"]) == (True, False, 1)
    assert code(start(own, 1)) == "photos_not_shared"
    share(own)
    assert start(own, 1).status_code == 202
    share(own, False)  # taken back before the work began
    eyes = Eyes()
    done = work(own, eyes)
    assert done["error"]["code"] == "photos_not_shared" and eyes.photos == []


def test_suggestions_are_marked_and_have_no_price(own: Own) -> None:
    for number in range(1, 4):
        send(own, number)
    share(own)
    assert code(start(own, 2)) == "draft_changed"  # not what the button said
    start(own, 3)
    eyes = Eyes({"category": "Dresses"}, '{"clear": false}', {"name": "Leather bag", "price": 5})
    assert work(own, eyes)["status"] == "succeeded"
    one, two, three = drafts(own)
    assert one["name"].startswith("Red dress") and one["category"] == "Dresses"
    assert one["suggested"] == ["name", "description", "category"] and one["looked"] == "done"
    assert (two["name"], two["looked"]) == ("", "unclear")
    assert three["name"] == "Bag"
    assert all(draft["price_minor"] is None for draft in (one, two, three))
    assert eyes.told[1] == {"categories": ["Dresses"]}  # so that similar goods stay together
    with Image.open(io.BytesIO(eyes.photos[0])) as photo:
        assert photo.format == "JPEG" and max(photo.size) == 768 and not photo.getexif()
    assert own.read("photo-drafts")["to_look_at"] == 0  # the unclear one is not asked about again


def test_typed_words_win_also_while_the_ai_looks(own: Own) -> None:
    send(own, 1)
    share(own)
    start(own, 1)
    eyes = Eyes()

    async def typing() -> None:
        change = {"$set": {"name": "My own name"}, "$inc": {"revision": 1}}
        await own.shop.db["photo_drafts"].update_one({}, change)

    eyes.meanwhile = typing
    work(own, eyes)
    [draft] = drafts(own)
    assert draft["name"] == "My own name" and draft["suggested"] == ["description", "category"]


def test_a_named_draft_is_not_looked_at(own: Own) -> None:
    send(own, 1)
    send(own, 2)
    edit(own, drafts(own)[0], name="Bag")
    share(own)
    assert own.read("photo-drafts")["to_look_at"] == 1
    start(own, 1)
    eyes = Eyes()
    work(own, eyes)
    assert len(eyes.photos) == 1 and drafts(own)[0]["name"] == "Bag"


@pytest.fixture
def paying(app: FastAPI, own: Own) -> Iterator[Any]:
    """Credits are on, and this owner has 100."""
    app.state.settings.owner_limits = "on"
    who = account_of(own.shop)
    own.shop.call(give_plan, own.shop.db, who, 100)
    own.shop.call(switch_on, own.shop.db)

    def count() -> int:
        found: int = own.shop.call(left, own.shop.db, who)
        return found

    yield count
    app.state.settings.owner_limits = "off"


@pytest.mark.parametrize(("photos", "price"), [(1, 1), (5, 1), (6, 2), (11, 3)])
def test_one_credit_for_each_five(own: Own, paying: Any, photos: int, price: int) -> None:
    for number in range(1, photos + 1):
        assert send(own, number).status_code == 201
    share(own)
    assert code(start(own, photos, price + 1)) == "price_changed"
    assert start(own, photos, price).status_code == 202
    assert paying() == 100 - price  # held
    assert work(own, Eyes())["status"] == "succeeded"
    assert paying() == 100 - price


def test_only_what_arrived_is_charged(own: Own, paying: Any) -> None:
    for number in range(1, 8):
        send(own, number)
    share(own)
    start(own, 7, 2)
    unclear = '{"clear": false}'
    done = work(own, Eyes({}, unclear, {}, ModelRefused("model_refused"), {}, {}, unclear))
    assert done["status"] == "succeeded"
    assert paying() == 99  # 4 of 7, so one of two came back


@pytest.mark.parametrize(
    ("problem", "says", "asked"),
    [
        (ModelRefused("model_used_up"), "seeing_used_up", 1),
        (ModelRefused("model_access"), "seeing_access", 1),
        (ModelUnavailable("off"), "seeing_unavailable", 9),  # 3 photos, 3 times each
    ],
)
def test_without_any_suggestion_nothing_is_charged(
    own: Own, paying: Any, problem: Exception, says: str, asked: int
) -> None:
    for number in range(1, 7):
        send(own, number)
    share(own)
    start(own, 6, 2)
    eyes = Eyes(*[problem] * 30)
    done = work(own, eyes)
    assert done["status"] == "failed" and done["error"]["code"] == says
    assert len(eyes.photos) == asked
    assert paying() == 100
    assert own.read("photo-drafts")["to_look_at"] == 6  # they can be tried again


def test_a_senseless_answer_is_asked_again_and_then_left(own: Own) -> None:
    send(own, 1)
    send(own, 2)
    share(own)
    start(own, 2)
    eyes = Eyes("I like it.", "$5", "Still no.", {})
    assert work(own, eyes)["status"] == "succeeded"
    one, two = drafts(own)
    assert (one["looked"], one["name"], two["looked"]) == ("failed", "", "done")


def test_switched_off_everything_else_works(app: FastAPI, own: Own) -> None:
    app.state.settings.seeing_model_provider = "off"
    send(own, 1)
    share(own)
    assert not own.read("photo-drafts")["can_suggest"]
    assert code(start(own, 1)) == "seeing_off"
    edit(own, drafts(own)[0], name="Bag", price_minor=500)
    assert post(own, "finish").status_code == 200


def test_a_helper_types_and_does_not_spend(app: FastAPI, own: Own) -> None:
    send(own, 1)
    own.shop.path = own.path
    helper = join(app, own.shop, products=True)
    seen = helper.get(f"{own.path}/photo-drafts").json()
    assert len(seen["drafts"]) == 1 and not seen["can_suggest"]
    for call, body in (("photo-drafts/suggest", {"photos": 1}), ("own/photos-allowed", None)):
        assert code(helper.post(f"{own.path}/{call}", json=body)) == "only_owner"
    wants = helper.put(f"{own.path}/own/photos-to-ai", json={"wanted": True})
    assert code(wants) == "only_owner"
