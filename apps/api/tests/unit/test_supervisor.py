"""The routing rule and the limit on sending work back (FR-007, FR-048)."""

from typing import Any

import pytest

from store_builder.agents import supervisor
from store_builder.agents.supervisor import (
    State,
    ready_steps,
    send_back,
    snapshot,
    start,
    supervise,
)


@pytest.fixture(autouse=True)
def later_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    """Finer inputs than today's, to show that only what depends on a change runs again."""
    monkeypatch.setitem(supervisor.READS, "brand", ["business.identity", "confirm_business.ok"])
    monkeypatch.setitem(
        supervisor.READS,
        "product",
        ["business.plan", "confirm_business.ok", "brand.id", "search.done"],
    )


def finish(state: State, step: str, **value: Any) -> None:
    rev = supervisor.next_rev(state, step)
    state["results"][step] = {"rev": rev, "value": value, "read": snapshot(state, step)}


def test_order_and_partial_reruns() -> None:
    state = start()
    assert ready_steps(state) == ["business"]
    finish(state, "business", identity="a", plan="a")
    assert ready_steps(state) == ["confirm_business"]
    finish(state, "confirm_business", ok=False)
    assert ready_steps(state) == []
    finish(state, "confirm_business", ok=True)
    assert ready_steps(state) == ["brand", "search"]  # the products need both
    finish(state, "brand", id="a")
    assert ready_steps(state) == ["search"]
    finish(state, "search", done=[])
    assert ready_steps(state) == ["product"]
    finish(state, "product")
    assert ready_steps(state) == ["review_content"]
    finish(state, "review_content")
    assert supervise(state).goto == "__end__"

    state["results"]["business"]["value"] = {"identity": "a", "plan": "b"}
    assert ready_steps(state) == ["product"]

    finish(state, "product")
    finish(state, "review_content")
    finish(state, "brand", id="b")
    assert ready_steps(state) == ["product"]  # another brand needs other texts


def test_work_is_sent_back_twice_and_then_left_to_the_owner() -> None:
    state = start()
    finish(state, "business", identity="a", plan="a")
    finish(state, "confirm_business", ok=True)
    finish(state, "brand", id="a")
    finish(state, "search", done=[])
    for _ in range(2):
        finish(state, "product")
        request = send_back(state, "product", "supervisor", "claim is not in the source")
        assert request
        state["requests"].append(request)
        assert ready_steps(state) == ["product"]
    finish(state, "product")
    assert send_back(state, "product", "supervisor", "still wrong") is None
    assert send_back(state, "product", "owner", "I want fewer")


def test_a_smaller_job_runs_only_its_own_steps() -> None:
    state = start()
    state["only"] = ["brand"]
    finish(state, "business", identity="a", plan="a")
    finish(state, "confirm_business", ok=True)
    assert ready_steps(state) == ["brand"]
    finish(state, "brand")
    assert supervise(state).goto == "__end__"


def test_failures_and_questions_come_first() -> None:
    state = start()
    state["questions"].append({"by": "business", "text": "Who?"})
    assert supervise(state).goto == "ask_owner"
    finish(state, "business", failed="model_unavailable")
    ended = supervise(state)
    assert ended.goto == "__end__" and ended.update == {"failure": "model_unavailable"}
