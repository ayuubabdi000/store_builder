"""The workflow that creates a store, or part of one.

Every step returns to the supervisor, which picks the next.

Progress is saved after each step, so a restarted worker continues where the last one stopped.
A step can therefore run twice, and saving its result twice must leave one result.
"""

from collections.abc import Awaitable, Callable
from dataclasses import asdict
from functools import partial
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from store_builder.agents import supervisor
from store_builder.agents.brand import read_business_spec, run_brand
from store_builder.agents.business import run_business, with_kept
from store_builder.agents.product import (
    Problem,
    fix_products,
    make_samples,
    search_ahead,
    suggest_products,
)
from store_builder.agents.review import find_problems, leave_to_owner
from store_builder.agents.schemas import Answer, BusinessSpec, Handoff, Plan
from store_builder.agents.supervisor import State
from store_builder.commerce.brand import latest_brand, save_generated, to_profile
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError
from store_builder.jobs.kinds import JobKind, Waiting
from store_builder.jobs.queue import FAILURES, ClaimedJob, JobFailed

# Increase whenever a waiting job could not continue in the new workflow.
VERSION = 1
NEW_STORE = Plan(
    request="create_store",
    artifacts=["business_spec", "brand", "catalog"],
    reason="The owner confirms a plan first. The brand follows from it, and then the products.",
)
NEW_BRAND = Plan(
    request="revise",
    artifacts=["brand"],
    reason="The owner wants a brand for the plan they confirmed. Nothing else changes.",
)

NEW_PRODUCTS = Plan(
    request="revise",
    artifacts=["catalog"],
    reason="The owner wants products for the plan they confirmed. The brand stays.",
)


async def _check_brief(store: StoreData) -> None:
    brief = await store.find_one("briefs", {})
    if brief is None or not brief.get("submitted_at"):
        raise AppError(
            409,
            "brief_not_submitted",
            "Your brief is not submitted yet.",
            "Complete and submit your brief first.",
            work_saved=True,
        )


async def _check_plan(store: StoreData) -> None:
    try:
        await read_business_spec(store)
    except JobFailed as failure:
        message, next_action = FAILURES[failure.code]
        raise AppError(409, failure.code, message, next_action, work_saved=True) from None


async def _from_brief(job: ClaimedJob) -> State:
    return supervisor.start()


async def _from_plan(target: str, only: list[str], job: ClaimedJob) -> State:
    """Starts after the confirmed plan, and runs only the steps that make one part of it."""
    spec = await read_business_spec(job.store)
    state = supervisor.start()
    state["only"] = only
    done: list[tuple[str, Record]] = [
        ("business", {"id": str(spec["id"])}),
        ("confirm_business", {"ok": True}),
    ]
    if target != "brand":
        done += [("brand", {}), ("search", {})]
    for step, value in done:
        state["results"].update(_finished(state, step, value)["results"])
    if job.answer:
        change = {"target": target, "rev": 0, "by": "owner", "why": job.answer["change"]}
        state["requests"].append(change)
    return state


async def _run(
    plan: Plan, begin: Callable[[ClaimedJob], Awaitable[State]], job: ClaimedJob
) -> Waiting | None:
    graph = _build(job)
    config: RunnableConfig = {"configurable": {"thread_id": str(job.id)}, "recursion_limit": 100}
    state = await graph.aget_state(config)
    pause = _pause(state)
    value: Any = None  # continue after a restart
    if not state.values:
        await job.set_plan(plan.model_dump())
        value = await begin(job)
    elif pause:
        if not job.answer or job.answer.get("key") != pause.key:
            return pause
        value = Command(resume=job.answer)
    if value is not None or state.next:
        await graph.ainvoke(value, config, durability="sync")
        state = await graph.aget_state(config)
    if state.values.get("failure"):
        raise JobFailed(state.values["failure"])
    return _pause(state)


CREATE_STORE = JobKind(partial(_run, NEW_STORE, _from_brief), _check_brief, VERSION)
CREATE_BRAND = JobKind(
    partial(_run, NEW_BRAND, partial(_from_plan, "brand", ["brand"])),
    _check_plan,
    VERSION,
    takes_request=True,
)
CREATE_PRODUCTS = JobKind(
    partial(_run, NEW_PRODUCTS, partial(_from_plan, "product", ["product", "review_content"])),
    _check_plan,
    VERSION,
    takes_request=True,
)


async def _run_samples(job: ClaimedJob) -> None:
    async with job.step("samples"):
        await make_samples(job)


CREATE_SAMPLES = JobKind(_run_samples, _check_plan)


def _pause(state: Any) -> Waiting | None:
    waiting = [i.value for task in state.tasks for i in task.interrupts]
    return Waiting(**waiting[0]) if waiting else None


def _build(job: ClaimedJob) -> Any:
    graph = StateGraph(State)
    # defer: with parallel steps, the supervisor waits for all of them.
    graph.add_node(
        "supervisor",
        supervisor.supervise,
        defer=True,
        destinations=(*supervisor.READS, "ask_owner", END),
    )
    graph.add_edge(START, "supervisor")
    steps: dict[str, Any] = {
        "ask_owner": _ask_owner,
        "business": _agent_step(job, "business", _business),
        "confirm_business": _confirm_business,
        "brand": _agent_step(job, "brand", _brand),
        "search": _agent_step(job, "search", _search),
        "product": _agent_step(job, "product", _product),
        "review_content": _agent_step(job, "review_content", _review_content),
    }
    for name, step in steps.items():
        graph.add_node(name, step)
        graph.add_edge(name, "supervisor")
    return graph.compile(checkpointer=job.services.checkpoints)


Update = dict[str, Any]


def _finished(state: State, step: str, value: Record, **more: Any) -> Update:
    entry = {
        "rev": supervisor.next_rev(state, step),
        "value": value,
        "read": supervisor.snapshot(state, step),
    }
    return {"results": {step: entry}, **more}


def _agent_step(
    job: ClaimedJob, name: str, act: Callable[[ClaimedJob, State], Awaitable[Update]]
) -> Callable[[State], Awaitable[Update]]:
    async def run(state: State) -> Update:
        try:
            async with job.step(name):
                return await act(job, state)
        except JobFailed as failure:
            # Raising here would throw away the results of steps running beside this one.
            return _finished(state, name, {"failed": failure.code})

    return run


# Pauses. A paused step runs again from its start, so it only waits.


def _ask_owner(state: State) -> Update:
    old = state["results"]["answers"]
    questions = supervisor.open_questions(state)
    reply = interrupt(
        {
            "question": "answer_questions",
            "key": f"answer_questions:{old['rev']}",
            "questions": [q["text"] for q in questions],
        }
    )
    value = dict(old["value"])
    for question, answer in zip(questions, reply["answers"], strict=True):
        pair = {"question": question["text"], "answer": answer}
        value[question["by"]] = [*value.get(question["by"], []), pair]
    return {"results": {"answers": {"rev": old["rev"] + 1, "value": value, "read": []}}}


def _confirm_business(state: State) -> Update:
    rev = state["results"]["business"]["rev"]
    reply = interrupt({"question": "confirm_business", "key": f"confirm_business:{rev}"})
    if reply.get("change"):
        request = supervisor.send_back(state, "business", "owner", reply["change"])
        return _finished(state, "confirm_business", {"ok": False}, requests=[request])
    return _finished(state, "confirm_business", {"ok": True})


# Agents


async def _business(job: ClaimedJob, state: State) -> Update:
    rev = supervisor.next_rev(state, "business")
    given = state["results"]["answers"]["value"].get("business")
    answers = None if given is None else [Answer(**pair) for pair in given]
    changes = [r["why"] for r in supervisor.open_requests(state, "business")]
    questions, spec, brief = await run_business(job, answers, changes[-1] if changes else None)

    spec_id = uuid5(NAMESPACE_URL, f"{job.id}/business/{rev}")
    if spec is not None:
        await _save_spec(job, spec_id, spec, brief, asked=bool(changes))
    handoff = Handoff(
        handoff_id=str(spec_id),
        job_id=str(job.id),
        artifact="business_spec",
        revision=rev,
        sender="business",
        to=["supervisor"],
        status="complete" if spec else "needs_information",
        read={"answers.business": state["results"]["answers"]["rev"]},
        assumptions=spec.assumptions if spec else [],
        content_ref=f"business_spec/{spec_id}" if spec else None,
    )
    await job.add_handoff(handoff.model_dump(by_alias=True))
    return _finished(
        state,
        "business",
        {"id": str(spec_id)},
        questions=[{"by": "business", "text": text} for text in questions],
    )


async def _save_spec(
    job: ClaimedJob, spec_id: UUID, spec: BusinessSpec, brief: Record, *, asked: bool
) -> None:
    """Saves the plan as an unconfirmed draft, if the brief is still the one that was read.

    `asked` means that the owner wanted something else in words. Then nothing is held against it.
    """
    old = brief.get("summary") or {}
    if old.get("id") == spec_id:
        return  # already saved, just before a restart
    kept: Record = {} if asked else brief.get("kept") or {}
    summary = {
        "id": spec_id,
        "revision": old.get("revision", 0) + 1,
        "model": job.services.model.name,
        **with_kept(spec.model_dump(), kept),
    }
    same = {"submitted_at": brief["submitted_at"], "summary.id": old.get("id")}
    changes = {"$set": {"summary": summary, "summary_confirmed_at": None, "kept": kept}}
    if await job.save("briefs", same, changes) is None:
        raise JobFailed("brief_changed")


async def _brand(job: ClaimedJob, state: State) -> Update:
    rev = supervisor.next_rev(state, "brand")
    changes = [r["why"] for r in supervisor.open_requests(state, "brand")]
    old = await latest_brand(job.store) if job.kind == "create_brand" else None
    profile, spec = await run_brand(
        job, to_profile(old) if old else None, changes[-1] if changes and old else None
    )

    brand_id = uuid5(NAMESPACE_URL, f"{job.id}/brand/{rev}")
    await save_generated(job, brand_id, profile)
    handoff = Handoff(
        handoff_id=str(brand_id),
        job_id=str(job.id),
        artifact="brand",
        revision=rev,
        sender="brand",
        to=["supervisor"],
        status="complete",
        read={"business.identity": spec["revision"]},
        assumptions=[],
        content_ref=f"brand/{brand_id}",
    )
    await job.add_handoff(handoff.model_dump(by_alias=True))
    return _finished(state, "brand", {"id": str(brand_id)})


async def _brings_photos(job: ClaimedJob) -> bool:
    """Whether the owner has added photos of their own products to the idea. Then nothing is found
    or invented for the new store. They name them afterwards, by hand or with the AI."""
    return job.kind == "create_store" and await job.store.find_one("photo_drafts", {}) is not None


async def _search(job: ClaimedJob, state: State) -> Update:
    """While the brand is made. What was found is kept, and the Product Agent goes on with it."""
    if await _brings_photos(job):
        return _finished(state, "search", {"done": {}})
    return _finished(state, "search", {"done": await search_ahead(job)})


async def _product(job: ClaimedJob, state: State) -> Update:
    rev = supervisor.next_rev(state, "product")
    asked = supervisor.open_requests(state, "product")
    returned = [Problem(**item) for r in asked for item in r.get("items", [])]
    if returned:
        await fix_products(job, returned)
    elif not await _brings_photos(job):
        searched = state["results"].get("search", {}).get("value", {}).get("done")
        await suggest_products(job, asked[-1]["why"] if asked else None, searched)

    drafts = await job.store.find("products", {"job_id": job.id, "status": "draft"}, limit=100)
    spec = await read_business_spec(job.store)
    planned = sum(category["count"] for category in spec["plan"]["categories"])
    complete = len(drafts) >= planned and not any(p["needs"] for p in drafts)
    handoff = Handoff(
        handoff_id=str(uuid5(NAMESPACE_URL, f"{job.id}/catalog/{rev}")),
        job_id=str(job.id),
        artifact="catalog",
        revision=rev,
        sender="product",
        to=["supervisor"],
        status="complete" if complete else "needs_information",
        read={"business.plan": spec["revision"]},
        assumptions=[],
        content_ref=f"catalog/{job.id}/{rev}" if drafts else None,
    )
    await job.add_handoff(handoff.model_dump(by_alias=True))
    return _finished(state, "product", {"count": len(drafts)})


async def _review_content(job: ClaimedJob, state: State) -> Update:
    """Sends each problem to the Product Agent, or to the owner after two returns (FR-048)."""
    if await _brings_photos(job):
        return _finished(state, "review_content", {"problems": 0})
    spec = await read_business_spec(job.store)
    problems = await find_problems(
        job,
        spec["identity"]["customers"],
        await latest_brand(job.store),
        texts=supervisor.next_rev(state, "review_content") == 1,
    )
    if not problems:
        return _finished(state, "review_content", {"problems": 0})
    why = " ".join(problem.text for problem in problems)
    request = supervisor.send_back(state, "product", "supervisor", why)
    if request is None:
        await leave_to_owner(job, problems)
        return _finished(state, "review_content", {"problems": len(problems)})
    request["items"] = [asdict(problem) for problem in problems]
    return _finished(state, "review_content", {"problems": len(problems)}, requests=[request])
