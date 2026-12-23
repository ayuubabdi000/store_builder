"""T111: check the seven-agent workflow's routing with stand-in agents (no model, no network).

The supervisor is a hub. After each round it compares what every step read with the current
values, and sends out every step that is out of date and ready. Parallel work, revisions, and
partial reruns all follow from that one rule. Run from apps/api:
    uv run python ../../experiments/agents/run.py
"""

import time
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.types import Command, interrupt

# step -> the parts of earlier results it reads ("artifact.*" means any change matters)
READS = {
    "business": ["brief.*", "answers.business"],
    "confirm_business": ["business.*"],
    "brand": ["business.identity", "confirm_business.ok"],
    "product": ["business.plan", "confirm_business.ok", "answers.product"],
    "review_content": ["brand.*", "product.*"],
    "approve_content": ["review_content.*"],
    "structure": ["business.commerce", "brand.voice", "product.catalog", "approve_content.ok"],
    "provision": ["structure.*", "brand.*"],
    "design": ["brand.look", "structure.sections", "provision.ok"],
    "code": ["design.*"],
    "check_store": ["provision.*", "code.*"],
    "review_store": ["check_store.*"],
    "approve_store": ["review_store.*"],
    "create_version": ["approve_store.ok"],
}
GATES = {"confirm_business", "approve_content", "approve_store"}
MAX_SENT_BACK = 2


def merge(old: dict, new: dict) -> dict:
    return {**old, **new}


def add(old: list, new: list) -> list:
    return old + new


class State(TypedDict, total=False):
    results: Annotated[dict[str, dict], merge]  # step -> {rev, value, read}
    requests: Annotated[list[dict], add]  # {target, rev, by, why}
    questions: Annotated[list[dict], add]  # {by, text}
    log: Annotated[list[tuple], add]
    outcome: str


def part(results: dict, ref: str) -> Any:
    name, key = ref.split(".")
    item = results.get(name)
    return None if item is None else item["rev"] if key == "*" else item["value"].get(key)


def snapshot(state: State, step: str) -> list:
    return [part(state["results"], ref) for ref in READS[step]]


def open_requests(state: State, step: str) -> list[dict]:
    rev = state["results"].get(step, {}).get("rev", 0)
    return [r for r in state["requests"] if r["target"] == step and r["rev"] == rev]


def fresh(state: State, step: str) -> bool:
    item = state["results"].get(step)
    return bool(item) and item["read"] == snapshot(state, step) and not open_requests(state, step)


def ready_steps(state: State) -> list[str]:
    """Out-of-date steps whose inputs are all up to date."""
    current: dict[str, bool] = {"brief": True, "answers": True}
    ready = []
    for step, refs in READS.items():  # dependency order
        inputs = [r.split(".")[0] for r in refs]
        inputs_ok = all(current[i] for i in inputs)
        for ref in refs:  # a gate must have said yes, not only been answered
            if ref.endswith(".ok") and part(state["results"], ref) is not True:
                inputs_ok = False
        current[step] = inputs_ok and fresh(state, step)
        if inputs_ok and not current[step]:
            ready.append(step)
    return ready


def supervisor(state: State) -> Command:
    if any(r["value"].get("failed") for r in state["results"].values()):
        return Command(goto="__end__", update={"outcome": "failed"})
    answered = state["results"]["answers"]["value"]
    if any(q["by"] not in answered for q in state["questions"]):
        return Command(goto="ask_owner")
    ready = ready_steps(state)
    if not ready:
        return Command(goto="__end__", update={"outcome": "done"})
    return Command(goto=ready, update={"log": [("dispatch", tuple(ready))]})


def ask_owner(state: State) -> dict:
    old = state["results"]["answers"]
    waiting = [q for q in state["questions"] if q["by"] not in old["value"]]
    reply = interrupt({"questions": waiting})
    return {"results": {"answers": {"rev": old["rev"] + 1, "value": {**old["value"], **reply}, "read": []}}}


def make_step(name: str, act):
    def node(state: State) -> dict:
        started = time.monotonic()
        rev = state["results"].get(name, {}).get("rev", 0) + 1
        out = {"value": {}, "requests": [], "questions": []}
        if name in GATES:
            reply = interrupt({"gate": name})
            out["value"] = {"ok": reply.get("ok", False)}
            out["requests"] = [request(state, t, "owner", why) for t, why in reply.get("change", {}).items()]
        else:
            act(state, rev, out)
        entry = {"rev": rev, "value": out["value"], "read": snapshot(state, name)}
        return {"results": {name: entry}, "requests": out["requests"], "questions": out["questions"],
                "log": [("ran", name, rev, started, time.monotonic())]}

    return node


def request(state: State, target: str, by: str, why: str) -> dict:
    return {"target": target, "rev": state["results"][target]["rev"], "by": by, "why": why}


def sent_back(state: State, target: str) -> int:
    return sum(r["target"] == target and r["by"] != "owner" for r in state["requests"])


def build(quirks: set[str]):
    """Stand-in agents. `quirks` switches on the problem that each scenario needs."""

    def business(s, rev, out):
        owner = [r["why"] for r in s["requests"] if r["target"] == "business"]
        out["value"] = {"identity": "youth fashion", "plan": f"plan{len(owner)}", "commerce": "USD"}

    def brand(s, rev, out):
        time.sleep(0.3)
        out["value"] = {"look": f"look{rev}", "voice": "direct", "failed": "brand_fails" in quirks}

    def product(s, rev, out):
        time.sleep(0.3)
        if "sizes" in quirks and "product" not in s["results"]["answers"]["value"]:
            out["questions"] = [{"by": "product", "text": "The supplier does not list sizes. Which will you sell?"}]
        out["value"] = {"catalog": f"catalog{rev}"}

    def review_content(s, rev, out):
        bad = ("claim" in quirks and s["results"]["product"]["rev"] == 1) or "always_claims" in quirks
        problem = bad and sent_back(s, "product") < MAX_SENT_BACK
        out["value"] = {"warning": bad and not problem}
        out["requests"] = [request(s, "product", "supervisor", "claim is not in the source")] if problem else []

    def structure(s, rev, out):
        asked = [r["by"] for r in s["requests"] if r["target"] == "structure"]
        out["value"] = {"sections": "hero,grid" + (",story" if "design" in asked else ""), "order": rev}

    def provision(s, rev, out):
        out["value"] = {"ok": True}

    def design(s, rev, out):
        short = "design_needs_section" in quirks and "story" not in s["results"]["structure"]["value"]["sections"]
        out["requests"] = [request(s, "structure", "design", "no section for the brand story")] if short else []
        out["value"] = {"spec": rev}

    def code(s, rev, out):
        out["value"] = {"patch": None if sent_back(s, "code") >= 3 else f"patch{rev}"}

    def check_store(s, rev, out):
        patch = s["results"]["code"]["value"]["patch"]
        bad = patch and ("build_always_fails" in quirks or ("build_fails_once" in quirks and patch == "patch1"))
        out["value"] = {"ok": not bad}
        out["requests"] = [request(s, "code", "worker", "build failed")] if bad else []

    def review_store(s, rev, out):
        out["value"] = {"standard_design": s["results"]["code"]["value"]["patch"] is None}

    def create_version(s, rev, out):
        out["value"] = {"version": rev}

    acts = dict(business=business, brand=brand, product=product, review_content=review_content, structure=structure,
                provision=provision, design=design, code=code, check_store=check_store, review_store=review_store,
                create_version=create_version)
    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor, defer=True, destinations=(*READS, "ask_owner", "__end__"))
    graph.add_node("ask_owner", ask_owner)
    graph.add_edge("ask_owner", "supervisor")
    for name in READS:
        graph.add_node(name, make_step(name, acts.get(name)))
        graph.add_edge(name, "supervisor")
    graph.add_edge(START, "supervisor")
    return graph.compile(checkpointer=InMemorySaver())


def play(quirks=(), replies=None):
    """Run to the end, answering each pause. `replies` lists answers for a gate, first to last."""
    app, replies = build(set(quirks)), {k: list(v) for k, v in (replies or {}).items()}
    config = {"configurable": {"thread_id": "job"}, "recursion_limit": 200}
    value: Any = {"results": {"brief": {"rev": 1, "value": {}, "read": []},
                              "answers": {"rev": 1, "value": {}, "read": []}},
                  "requests": [], "questions": [], "log": []}
    pauses = []
    while True:
        app.invoke(value, config)
        waiting = [i for t in app.get_state(config).tasks for i in t.interrupts]
        if not waiting:
            break
        assert len(waiting) == 1, "the owner is asked one thing at a time"
        pause = waiting[0].value
        name = pause.get("gate", "question")
        pauses.append(name)
        if name == "question":
            value = Command(resume={q["by"]: "S, M, L, XL" for q in pause["questions"]})
        else:
            value = Command(resume=replies[name].pop(0) if replies.get(name) else {"ok": True})
    state = app.get_state(config).values
    runs = [e for e in state["log"] if e[0] == "ran"]
    return state, pauses, {n: sum(r[1] == n for r in runs) for n in READS}, runs


def main() -> None:
    results = []

    def check(name: str, ok: bool) -> None:
        results.append(ok)
        print("PASS" if ok else "FAIL", name)

    state, pauses, count, runs = play()
    check("a clean run uses each step once and asks the owner three times",
          set(count.values()) == {1} and pauses == ["confirm_business", "approve_content", "approve_store"])
    times = {r[1]: r[3:] for r in runs}
    check("Brand and Product overlap in time",
          max(times["brand"][0], times["product"][0]) < min(times["brand"][1], times["product"][1]))

    _, _, count, _ = play(["claim"])
    check("a catalog problem reruns Product only", (count["product"], count["brand"], count["business"]) == (2, 1, 1))

    _, pauses, count, _ = play(["sizes"])
    check("a missing fact is asked once, then Product continues",
          pauses.count("question") == 1 and (count["product"], count["brand"]) == (2, 1))

    state, _, count, _ = play(["always_claims"])
    check("a problem that is never fixed goes to the owner after two returns",
          count["product"] == 3 and state["results"]["review_content"]["value"]["warning"])

    _, _, count, _ = play(["design_needs_section"])
    check("Design can ask for a section, and only later steps rerun",
          (count["structure"], count["design"], count["brand"], count["product"]) == (2, 2, 1, 1))

    _, _, count, _ = play(["build_fails_once"])
    check("a failed build returns to Code only", (count["code"], count["design"]) == (2, 1))

    state, _, count, _ = play(["build_always_fails"])
    check("after three failed attempts the standard design is used",
          count["code"] == 4 and state["results"]["review_store"]["value"]["standard_design"]
          and state["outcome"] == "done")

    _, pauses, count, _ = play(replies={"confirm_business": [{"change": {"business": "lower prices"}}, {"ok": True}]})
    check("a corrected business specification is confirmed again before any other work",
          (count["business"], count["brand"], pauses.count("confirm_business")) == (2, 1, 2))

    _, _, count, _ = play(replies={"approve_content": [{"change": {"brand": "bolder"}}, {"ok": True}]})
    check("changing the brand leaves the catalog alone", (count["brand"], count["product"]) == (2, 1))

    _, _, count, _ = play(replies={"approve_store": [{"change": {"structure": "bags first"}}, {"ok": True}]})
    check("reordering sections does not rerun Design or Code",
          (count["structure"], count["provision"], count["design"], count["code"]) == (2, 2, 1, 1))

    state, _, count, _ = play(["brand_fails"])
    check("a failed agent stops the job but keeps the work done beside it",
          state["outcome"] == "failed" and "product" in state["results"] and count["structure"] == 0)

    print(f"{sum(results)} of {len(results)} passed")
    raise SystemExit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
