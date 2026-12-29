"""The supervisor's fixed rules: which step runs next, and who fixes a problem.

One rule drives the workflow: run every step that is out of date and whose inputs are ready.
The routing was first tested in experiments/agents/run.py.
"""

from typing import Annotated, Any, TypedDict

from langgraph.graph import END
from langgraph.types import Command

# step: the parts of earlier results it reads. "x.*" means that any change to x matters, and
# "x.ok" that x must have said yes. Steps are listed in dependency order.
READS: dict[str, list[str]] = {
    "business": ["brief.*", "answers.business"],
    "confirm_business": ["business.*"],
    "brand": ["business.id", "confirm_business.ok"],
    # Beside the brand, because searching needs nothing of it.
    "search": ["business.id", "confirm_business.ok"],
    # After the brand, because its texts follow the tone and the words of it (009, L5).
    "product": ["business.id", "confirm_business.ok", "brand.id", "search.done"],
    "review_content": ["brand.*", "product.*"],
}
MAX_RETURNS = 2  # for each agent and job, not counting what the owner asks for

Result = dict[str, Any]  # rev, value, read


def merge(old: dict[str, Result], new: dict[str, Result]) -> dict[str, Result]:
    return {**old, **new}


def add(old: list[Any], new: list[Any]) -> list[Any]:
    return old + new


class State(TypedDict, total=False):
    results: Annotated[dict[str, Result], merge]  # latest result of each step
    requests: Annotated[list[dict[str, Any]], add]  # work sent back: target, rev, by, why
    questions: Annotated[list[dict[str, str]], add]  # facts needed from the owner: by, text
    only: list[str]  # the steps that this kind of job may run. All of them if absent.
    failure: str


def start() -> State:
    ready = {"rev": 1, "value": {}, "read": []}
    return {"results": {"brief": ready, "answers": ready}, "requests": [], "questions": []}


def _part(results: dict[str, Result], ref: str) -> Any:
    name, key = ref.split(".")
    item = results.get(name)
    return None if item is None else item["rev"] if key == "*" else item["value"].get(key)


def snapshot(state: State, step: str) -> list[Any]:
    """The current version of everything the step reads."""
    return [_part(state["results"], ref) for ref in READS[step]]


def next_rev(state: State, step: str) -> int:
    return int(state["results"].get(step, {}).get("rev", 0)) + 1


def open_requests(state: State, step: str) -> list[dict[str, Any]]:
    rev = next_rev(state, step) - 1
    return [r for r in state["requests"] if r["target"] == step and r["rev"] == rev]


def _up_to_date(state: State, step: str) -> bool:
    item = state["results"].get(step)
    return (
        item is not None
        and item["read"] == snapshot(state, step)
        and not open_requests(state, step)
    )


def ready_steps(state: State) -> list[str]:
    current = {"brief": True, "answers": True}
    ready = []
    for step, refs in READS.items():
        inputs_ready = all(
            current[ref.split(".")[0]]
            and (not ref.endswith(".ok") or _part(state["results"], ref) is True)
            for ref in refs
        )
        current[step] = inputs_ready and _up_to_date(state, step)
        if inputs_ready and not current[step] and step in state.get("only", READS):
            ready.append(step)
    return ready


def open_questions(state: State) -> list[dict[str, str]]:
    answered = state["results"]["answers"]["value"]
    return [q for q in state["questions"] if q["by"] not in answered]


def send_back(state: State, target: str, by: str, why: str) -> dict[str, Any] | None:
    """A request to fix a problem, or None once the owner should decide instead (FR-048)."""
    returned = sum(r["target"] == target and r["by"] != "owner" for r in state["requests"])
    if by != "owner" and returned >= MAX_RETURNS:
        return None
    return {"target": target, "rev": state["results"][target]["rev"], "by": by, "why": why}


def supervise(state: State) -> Command[str]:
    for result in state["results"].values():
        if "failed" in result["value"]:
            return Command(goto=END, update={"failure": result["value"]["failed"]})
    if open_questions(state):
        return Command(goto="ask_owner")
    return Command(goto=ready_steps(state) or END)
