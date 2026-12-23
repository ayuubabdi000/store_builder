"""The workflow that creates a store, or part of one.

Every step returns to the supervisor, which picks the next.

Progress is saved after each step, so a restarted worker continues where the last one stopped.
A step can therefore run twice, and saving its result twice must leave one result.
"""

from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from store_builder.agents import supervisor
from store_builder.agents.brand import read_business_spec, run_brand
from store_builder.agents.business import run_business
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
    artifacts=["business_spec", "brand"],
    reason="A new store starts with a plan that its owner confirms, and then gets a brand.",
)
NEW_BRAND = Plan(
    request="revise",
    artifacts=["brand"],
    reason="The owner wants a brand for the plan they confirmed. Nothing else changes.",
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


async def _from_plan(job: ClaimedJob) -> State:
    """Starts after the confirmed plan, so that only the brand is out of date."""
    spec = await read_business_spec(job.store)
    state = supervisor.start()
    for step, value in (("business", {"id": str(spec["id"])}), ("confirm_business", {"ok": True})):
        state["results"].update(_finished(state, step, value)["results"])
    if job.answer:
        change = {"target": "brand", "rev": 0, "by": "owner", "why": job.answer["change"]}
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
    partial(_run, NEW_BRAND, _from_plan), _check_plan, VERSION, takes_request=True
)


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
        await _save_spec(job, spec_id, spec, brief)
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


async def _save_spec(job: ClaimedJob, spec_id: UUID, spec: BusinessSpec, brief: Record) -> None:
    """Saves the plan as an unconfirmed draft, if the brief is still the one that was read."""
    old = brief.get("summary") or {}
    if old.get("id") == spec_id:
        return  # already saved, just before a restart
    summary = {
        "id": spec_id,
        "revision": old.get("revision", 0) + 1,
        "model": job.services.model.name,
        **spec.model_dump(),
    }
    same = {"submitted_at": brief["submitted_at"], "summary.id": old.get("id")}
    changes = {"$set": {"summary": summary, "summary_confirmed_at": None}}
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
