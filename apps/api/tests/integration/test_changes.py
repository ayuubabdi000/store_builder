"""Asking for a change in plain words, and accepting or discarding it (AX-06 to AX-08, AX-10)."""

import asyncio
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.agents import edit_steps
from store_builder.app import create_app
from store_builder.commerce.versions import rebuild
from store_builder.core.database import JobQueueData, StoreData
from store_builder.jobs.worker import Worker
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.previews.links import Signer
from tests.conftest import ORIGIN
from tests.fakes.coding_model import FakeModel
from tests.fakes.sandbox import NOTICE, FakeSandboxes, page
from tests.integration.test_provisioning import FAILED, build, own_store, ready, view
from tests.shop import Shop

STYLES = "src/styles/store.css"
DESIGN = {
    "style": {"corners": "square"},
    "sections": [{"name": "header", "phone": "one row", "computer": "one row"}],
    "files": [STYLES],
    "checks": ["Buttons are square"],
}


def code(files: dict[str, str] | None = None, **more: Any) -> Callable[[Any], dict[str, Any]]:
    """An answer with these files, or with one more rule at the end of the styles."""

    def write(data: dict[str, Any]) -> dict[str, Any]:
        changed = {STYLES: data["files"][STYLES] + "\n.button { border-radius: 0; }\n"}
        return {
            "files": changed if files is None else files,
            "summary": "Buttons are square now.",
            **more,
        }

    return write


def model(*codes: Any, design: Any = DESIGN) -> FakeModel:
    return FakeModel({}, design=[design], code=list(codes or [code()]))


@pytest.fixture
def store(shop: Shop) -> Shop:
    ready(shop)
    assert build(shop)["status"] == "succeeded"
    shop.sandboxes = FakeSandboxes()
    return shop


def ask(shop: Shop, answers: FakeModel, request: str = "Make the buttons square") -> dict:
    started = shop.post("jobs", {"kind": "edit_store", "request": request})
    assert started.status_code == 202, started.text
    return shop.work(answers)


def changes(shop: Shop) -> list[dict]:
    return shop.client.get(f"{shop.path}/changes").json()


def change(shop: Shop) -> dict:
    return shop.client.get(f"{shop.path}/changes/{changes(shop)[0]['id']}").json()


def decide(shop: Shop, how: str) -> Any:
    return shop.post(f"changes/{changes(shop)[0]['id']}/{how}")


def source(shop: Shop, version_id: Any = None) -> dict[str, bytes]:
    store = own_store(shop)
    data = StoreData(shop.db, store["_id"])
    return shop.call(rebuild, data, version_id or store["current_version_id"])


def test_a_change_is_shown_then_accepted(store: Shop) -> None:
    before, first = source(store), own_store(store)
    asked = model()
    job = ask(store, asked)
    assert job["status"] == "succeeded", job
    assert [s["name"] for s in job["steps"]] == ["design_change", "write_change", "check_change"]
    [listed], shown = changes(store), change(store)
    assert listed["diff"] == "" and shown["status"] == "ready" and not shown["outdated"]
    assert shown["request"] == "Make the buttons square"
    assert shown["summary"] == "Buttons are square now."
    assert [c["name"] for c in shown["checks"]] == ["types", "build", "pages"]
    # The difference names each changed file, and nothing else.
    assert [line for line in shown["diff"].splitlines() if line.startswith("diff")] == [
        f"diff --git a/{STYLES} b/{STYLES}"
    ]
    added = [x for x in shown["diff"].splitlines() if x[:1] == "+" and x[:3] != "+++"]
    assert "+.button { border-radius: 0; }" in added
    # The developer gets the design and the request, and the store has not changed yet.
    [sent] = asked.sent("code")
    assert sent["design"]["checks"] == ["Buttons are square"]
    assert "src/app/layout.tsx" in sent["files"] and "package.json" not in sent["files"]
    assert own_store(store) == first and source(store) == before

    accepted = decide(store, "accept")
    assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"
    after = source(store)
    assert [path for path in after if after[path] != before.get(path)] == [STYLES]
    assert view(store)["version"] == 2 and view(store)["own_design"]
    assert source(store, first["current_version_id"]) == before
    versions = store.client.get(f"{store.path}/versions").json()
    assert versions[0]["checks"] == ["types", "build", "pages"]
    assert decide(store, "accept").status_code == 409
    assert decide(store, "discard").status_code == 409
    assert len(store.records("store_versions")) == 2

    # A later change starts from the accepted one.
    assert ask(store, model(code({"src/components/Line.tsx": "export const a = 1;"})))
    assert decide(store, "accept").status_code == 200
    latest = source(store)
    assert latest[STYLES] == after[STYLES] and latest["src/components/Line.tsx"]


def test_a_discarded_change_leaves_nothing(store: Shop) -> None:
    before, first = source(store), own_store(store)
    ask(store, model())
    assert decide(store, "discard").json()["status"] == "discarded"
    assert own_store(store) == first and source(store) == before
    assert decide(store, "accept").status_code == 409
    assert len(store.records("store_versions")) == 1


@pytest.mark.parametrize("what", ["types", "pages"])
def test_a_broken_change_can_never_be_accepted(store: Shop, what: str) -> None:
    first = own_store(store)
    if what == "types":
        store.sandboxes = FakeSandboxes(FAILED)
    else:
        store.sandboxes.page = lambda message: page(NOTICE, 500 if message["page"] == 2 else 200)
    asked = model()
    job = ask(store, asked)
    assert job["status"] == "failed" and job["error"]["code"] == "change_failed"
    assert len(asked.sent("code")) == 3
    told = asked.sent("code")[1]["messages"][-1]["content"]
    assert ("line 3: Bad." if what == "types" else "The page /products/") in told
    shown = change(store)
    assert shown["status"] == "failed" and shown["checks"][-1]["name"] == what
    assert not shown["checks"][-1]["passed"] and shown["checks"][-1]["problems"]
    assert decide(store, "accept").status_code == 409
    # Nor by asking for its preview.
    assert store.post("previews", {"change_id": shown["id"]}).status_code == 404
    assert own_store(store) == first


def test_the_agent_can_correct_itself(store: Shop) -> None:
    wrong = code({"src/lib/commerce.ts": "export {};"})
    bad = code({"src/components/A.tsx": 'import fs from "fs";'})
    asked = model(wrong, bad, code())
    assert ask(store, asked)["status"] == "succeeded"
    assert "src/lib/commerce.ts" in asked.sent("code")[1]["messages"][-1]["content"]
    assert "'fs' may not be imported" in asked.sent("code")[2]["messages"][-1]["content"]
    assert len(store.sandboxes.sent) == 1  # neither one was ever built
    [denied] = store.records("events", {"type": "tool.denied"})
    assert denied["details"]["path"] == "src/lib/commerce.ts"


@pytest.mark.parametrize(
    "path",
    ["package.json", ".env", "../../apps/api/src/store_builder/app.py", "src/app/layout.tsx"],
)
def test_a_protected_file_is_never_written(store: Shop, path: str) -> None:
    before = source(store)
    job = ask(store, model(code({path: "x"})))
    assert job["error"]["code"] == "change_failed" and not store.sandboxes.sent
    assert source(store) == before and change(store)["diff"] == ""


def test_the_notice_must_be_on_every_page(store: Shop) -> None:
    store.sandboxes.page = lambda message: page("Just a shop")
    job = ask(store, model())
    assert job["error"]["code"] == "change_failed"
    assert "test store" in str(change(store)["checks"])


def test_the_shared_styles_stay_as_they_are(store: Shop) -> None:
    asked = model(code({"src/styles/globals.css": "p { color: red; }"}), code())
    assert ask(store, asked)["status"] == "succeeded"
    told = asked.sent("code")[1]["messages"][-1]["content"]
    assert "Write the rules that differ in src/styles/store.css" in told


def test_an_empty_answer_is_asked_for_again(store: Shop) -> None:
    """Some models think and then say nothing. The agent's last correction is kept."""
    asked = model(code({"package.json": "{}"}), "", code())
    assert ask(store, asked)["status"] == "succeeded"
    first, second, third = asked.sent("code")
    assert len(first["messages"]) == 2 and len(second["messages"]) == 4
    assert third["messages"][:4] == second["messages"]
    assert "You have no tools" in third["messages"][4]["content"]


def test_a_refusal_says_why(store: Shop) -> None:
    asked = model(design={"refusal": "Prices are changed on the Products page."})
    assert ask(store, asked, "Make everything free")["status"] == "succeeded"
    shown = change(store)
    assert shown["status"] == "refused"
    assert shown["summary"] == "Prices are changed on the Products page."
    assert not asked.sent("code") and decide(store, "accept").status_code == 409


def test_nothing_to_change_is_not_a_failure(store: Shop) -> None:
    asked = model(code({}, unmet_checks=["That page may not be changed."]))
    assert ask(store, asked)["status"] == "succeeded"
    shown = change(store)
    assert shown["status"] == "no_change" and "may not be changed" in shown["summary"]


def test_one_question_waits_for_the_owner(store: Shop) -> None:
    job = ask(store, model(design={"question": "Which blue, light or dark?"}), "Make it blue")
    assert job["status"] == "waiting_for_approval"
    assert job["questions"] == ["Which blue, light or dark?"]
    assert store.post(f"jobs/{job['id']}/answers", {"answers": ["Dark"]}).status_code == 200
    asked = model()
    assert store.work(asked)["status"] == "succeeded"
    [sent] = asked.sent("design")
    assert (sent["request"], sent["answer"]) == ("Make it blue", "Dark")
    assert change(store)["status"] == "ready"


def test_a_request_is_needed_and_a_store_too(store: Shop, shop: Shop) -> None:
    missing = store.post("jobs", {"kind": "edit_store"})
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "request_missing"


def test_a_store_must_exist_first(shop: Shop) -> None:
    refused = shop.post("jobs", {"kind": "edit_store", "request": "Make it blue"})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "store_missing"


def test_an_older_change_cannot_replace_a_newer_one(store: Shop) -> None:
    ask(store, model())
    ask(store, model(code({"src/components/Line.tsx": "export const a = 1;"})))
    newer, older = changes(store)
    assert store.post(f"changes/{newer['id']}/accept").status_code == 200
    refused = store.post(f"changes/{older['id']}/accept")
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "change_outdated"
    assert next(c for c in changes(store) if c["id"] == older["id"])["outdated"]
    assert view(store)["version"] == 2


def test_nothing_is_accepted_while_the_store_is_worked_on(store: Shop) -> None:
    ask(store, model())
    store.post("jobs", {"kind": "edit_store", "request": "Another one"})
    refused = decide(store, "accept") if len(changes(store)) == 1 else None
    assert refused and refused.json()["error"]["code"] == "job_running"


@pytest.mark.parametrize(
    ("problem", "code_"),
    [
        (ModelUnavailable("off"), "model_unavailable"),
        (ModelRefused("model_access"), "model_access"),
    ],
)
def test_a_service_problem_is_explained(store: Shop, problem: Exception, code_: str) -> None:
    job = ask(store, model(problem))
    assert job["error"]["code"] == code_
    assert change(store)["status"] == "failed" and "AI service" in change(store)["summary"]


def test_a_cancelled_change_says_so(store: Shop) -> None:
    job = ask(store, model(design={"question": "Which one?"}))
    assert store.post(f"jobs/{job['id']}/cancel").status_code == 200
    assert change(store)["status"] == "cancelled"


def test_a_stopped_change_continues(store: Shop) -> None:
    """The worker stops after the design. Another one does not design it again."""
    asked = model()

    async def stopped() -> None:
        reached = asyncio.Event()

        async def hang(*_: Any) -> None:
            reached.set()
            await asyncio.Event().wait()

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(edit_steps, "run_code", hang)
            worker = Worker(JobQueueData(store.db), services=store.services(asked))
            running = asyncio.create_task(worker.run_next())
            async with asyncio.timeout(60):
                await reached.wait()
            running.cancel()
            await asyncio.wait({running})

    store.post("jobs", {"kind": "edit_store", "request": "Make it square"})
    store.call(stopped)
    assert store.work(asked)["status"] == "succeeded"
    assert len(asked.sent("design")) == len(asked.sent("code")) == 1
    assert len(changes(store)) == 1 and change(store)["status"] == "ready"


def test_changes_belong_to_one_store(app: FastAPI, store: Shop, checkpoints: Any) -> None:
    ask(store, model())
    mine = changes(store)[0]["id"]
    second = create_app(app.state.settings)
    with TestClient(second, headers={"Origin": ORIGIN}) as client:
        other = Shop(second, client, checkpoints, "other@example.com")
        for path in (store.path, other.path):
            assert client.get(f"{path}/changes/{mine}").status_code == 404
            for how in ("accept", "discard"):
                assert client.post(f"{path}/changes/{mine}/{how}").status_code == 404
            assert client.post(f"{path}/previews", json={"change_id": mine}).status_code in (
                404,
                409,
            )
    assert change(store)["status"] == "ready"
    assert store.client.get(f"{store.path}/changes/{UUID(int=1)}").status_code == 404
    # The address names the store, and the sealed link the version that it opens.
    address = store.post("previews", {"change_id": mine}).json()["address"]
    assert store.path.rpartition("/")[2].replace("-", "") in address
    signer = Signer(app.state.settings.preview_signing_secret.get_secret_value())
    opened = signer.read("link", address.rpartition("/")[2])
    assert opened is not None and opened.version_id == UUID(mine)
