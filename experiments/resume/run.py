"""T007: kill a LangGraph job at every step and check that a new process resumes it.

Each run happens in its own process that exits abruptly (os._exit) just after a chosen
step does its work, so nothing in memory survives. Run from apps/api:
    uv run python ../../experiments/resume/run.py
"""

import asyncio
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict

from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pymongo import MongoClient

URI = "mongodb://127.0.0.1:27018/?directConnection=true"
DB = "sb_experiment_resume"
STEPS = ["summary", "brand", "approval", "products"]
CRASH = 42


class State(TypedDict, total=False):
    summary: str
    brand: str
    approval: str
    products: str


def worker(job: str, crash_at: str, action: str, mode: str) -> None:
    client: MongoClient = MongoClient(URI)
    runs = client[DB]["runs"]

    def step(name: str):
        def node(state: State) -> State:
            value = interrupt("approve the brand?") if name == "approval" else f"{name}-done"
            runs.insert_one({"job": job, "step": name})
            if name == crash_at:
                os._exit(CRASH)  # work done, but its checkpoint is not saved yet
            return {name: value}

        return node

    graph = StateGraph(State)
    previous = START
    for name in STEPS:
        graph.add_node(name, step(name))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, END)
    app = graph.compile(checkpointer=MongoDBSaver(client, db_name=DB))
    config = {"configurable": {"thread_id": job}}
    value = {"start": {}, "resume": None, "approve": Command(resume="yes")}[action]
    if mode == "async":
        async def main():
            await app.ainvoke(value, config, durability="sync")
            return await app.aget_state(config)

        state = asyncio.run(main())
    else:
        app.invoke(value, config, durability="sync")
        state = app.get_state(config)
    print(f"{','.join(state.next) or 'finished'}|{state.values.get('approval', '')}")


def run(job: str, crash_at: str, action: str, mode: str) -> tuple[int, str]:
    done = subprocess.run(  # noqa: S603
        [sys.executable, __file__, job, crash_at, action, mode],
        capture_output=True, text=True, timeout=60,
    )
    if done.returncode not in (0, CRASH):
        raise SystemExit(done.stderr[-2000:])
    return done.returncode, done.stdout.strip()


def scenario(crash_at: str, mode: str) -> bool:
    job = uuid.uuid4().hex
    trail = []
    before_approval = crash_at in ("summary", "brand")
    trail.append(run(job, crash_at, "start", mode))
    if before_approval:
        trail.append(run(job, "none", "resume", mode))
    trail.append(run(job, crash_at if not before_approval else "none", "approve", mode))
    if trail[-1][0] == CRASH:
        # the answer was saved with the checkpoint, or has to be sent again
        trail.append(run(job, "none", "resume", mode))
        if trail[-1][1].startswith("approval"):
            trail.append(run(job, "none", "approve", mode))
    counts = {
        name: MongoClient(URI)[DB]["runs"].count_documents({"job": job, "step": name})
        for name in STEPS
    }
    expected = {name: 2 if name == crash_at else 1 for name in STEPS}
    ok = trail[-1][1] == "finished|yes" and counts == expected
    print(f"{'PASS' if ok else 'FAIL'} {mode:5} crash at {crash_at:9} runs={counts} trail={trail}")
    return ok


if __name__ == "__main__":
    if len(sys.argv) == 5:
        worker(*sys.argv[1:])
    else:
        cases = [(n, m) for m in ("sync", "async") for n in ("none", *STEPS)]
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda case: scenario(*case), cases))
        MongoClient(URI).drop_database(DB)
        sys.exit(0 if all(results) else 1)
