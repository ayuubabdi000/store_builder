"""The Vercel connection against a pretend Vercel, built from its documentation."""

import base64
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from store_builder.core.config import Settings
from store_builder.deployments.base import PublishRefused, PublishUnavailable, Release
from store_builder.deployments.providers import open_publisher
from store_builder.deployments.vercel import VercelPublisher

BASE: dict[str, Any] = {"mongodb_uri": "mongodb://x", "_env_file": None}
DEPLOYMENT = uuid4()
RELEASE = Release(DEPLOYMENT, "store-1", {"src/a.ts": b"\xff1"}, {"STORE_PUBLIC_ID": "p"})
QUEUED = {"id": "dpl_1", "url": "store-1-abc.vercel.app", "readyState": "QUEUED"}


class Vercel:
    """Remembers every request, and answers with `answers[(method, path)]`."""

    def __init__(self, **changes: Any) -> None:
        self.requests: list[httpx.Request] = []
        self.answers: dict[str, tuple[int, Any]] = {
            "POST /v11/projects": (200, {"id": "prj_1"}),
            "PATCH /v9/projects/store-1": (200, {"autoAssignCustomDomains": False}),
            "POST /v10/projects/store-1/env": (201, {"created": [], "failed": []}),
            "POST /v13/deployments": (200, QUEUED),
            "GET /v7/deployments": (200, {"deployments": []}),
            **changes,
        }
        self.publisher = VercelPublisher("secret", "team_1", httpx.MockTransport(self.answer))

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        status, body = self.answers[f"{request.method} {request.url.path}"]
        if status == 0:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(status, json=body)


async def test_a_new_build_is_not_public() -> None:
    vercel = Vercel()
    built = await vercel.publisher.create(RELEASE)
    assert (built.id, built.state) == ("dpl_1", "building")
    assert built.address == "https://store-1-abc.vercel.app"
    project, addresses, env, deployment = [
        json.loads(request.content) for request in vercel.requests
    ]
    assert project["ssoProtection"] is None  # shoppers must not meet a sign-in page
    # Otherwise Vercel shows the first build at the project's own address before it is tested.
    assert addresses == {"autoAssignCustomDomains": False}
    assert [(one["key"], one["value"]) for one in env] == [("STORE_PUBLIC_ID", "p")]
    # Without a target, no public address moves to it.
    assert "target" not in deployment
    assert deployment["meta"] == {"deployment": DEPLOYMENT.hex}
    [file] = deployment["files"]
    assert file["file"] == "src/a.ts" and base64.b64decode(file["data"]) == b"\xff1"
    for request in vercel.requests:
        assert request.headers["authorization"] == "Bearer secret"
        assert request.url.params["teamId"] == "team_1"


async def test_an_existing_project_is_used_again() -> None:
    vercel = Vercel(**{"POST /v11/projects": (409, {"error": {}})})
    assert (await vercel.publisher.create(RELEASE)).id == "dpl_1"


@pytest.mark.parametrize(
    "answer",
    [
        {"POST /v10/projects/store-1/env": (201, {"failed": [{"error": {}}]})},
        {"PATCH /v9/projects/store-1": (200, {"autoAssignCustomDomains": True})},
        {"PATCH /v9/projects/store-1": (200, {})},
    ],
)
async def test_settings_that_were_not_saved_stop_it(answer: dict[str, Any]) -> None:
    vercel = Vercel(**answer)
    with pytest.raises(PublishRefused):
        await vercel.publisher.create(RELEASE)
    assert all(request.url.path != "/v13/deployments" for request in vercel.requests)


async def test_finding_an_earlier_build() -> None:
    others = [{"uid": "dpl_9", "meta": {"deployment": uuid4().hex}}, {"uid": "dpl_8"}]
    vercel = Vercel(**{"GET /v7/deployments": (200, {"deployments": others})})
    assert await vercel.publisher.find("store-1", DEPLOYMENT) is None
    ours = {"uid": "dpl_1", "meta": {"deployment": DEPLOYMENT.hex}}
    vercel.answers["GET /v7/deployments"] = (200, {"deployments": [*others, ours]})
    vercel.answers["GET /v13/deployments/dpl_1"] = (200, QUEUED)
    found = await vercel.publisher.find("store-1", DEPLOYMENT)
    assert found and found.id == "dpl_1"


@pytest.mark.parametrize(
    ("said", "state"),
    [
        ("READY", "ready"),
        ("ERROR", "failed"),
        ("CANCELED", "failed"),
        ("INITIALIZING", "building"),
        ("SOMETHING_NEW", "building"),
    ],
)
async def test_build_states(said: str, state: str) -> None:
    vercel = Vercel(**{"GET /v13/deployments/dpl_1": (200, {**QUEUED, "readyState": said})})
    assert (await vercel.publisher.read("dpl_1")).state == state


@pytest.mark.parametrize(
    ("status", "body", "problem"),
    [
        (401, {}, "publish_access"),
        (403, {}, "publish_access"),
        (402, {}, "publish_account"),
        (400, {}, "publish_refused"),
        (429, {}, None),
        (503, {}, None),
        (0, {}, None),
        (200, {}, None),
        (200, {**QUEUED, "url": "evil.example"}, None),
    ],
)
async def test_problems(status: int, body: Any, problem: str | None) -> None:
    vercel = Vercel(**{"GET /v13/deployments/dpl_1": (status, body)})
    with pytest.raises(PublishRefused if problem else PublishUnavailable) as raised:
        await vercel.publisher.read("dpl_1")
    if isinstance(raised.value, PublishRefused):
        assert raised.value.code == problem
    assert "secret" not in str(raised.value)


async def test_going_live_and_repeating_it() -> None:
    alias = "POST /v2/deployments/dpl_1/aliases"
    vercel = Vercel(**{alias: (200, {"alias": "bee-1.vercel.app"})})
    assert await vercel.publisher.make_live("dpl_1", "bee-1") == "https://bee-1.vercel.app"
    vercel.answers[alias] = (409, {})
    vercel.answers["GET /v4/aliases/bee-1.vercel.app"] = (200, {"deploymentId": "dpl_1"})
    assert await vercel.publisher.make_live("dpl_1", "bee-1") == "https://bee-1.vercel.app"
    vercel.answers["GET /v4/aliases/bee-1.vercel.app"] = (200, {"deploymentId": "dpl_7"})
    with pytest.raises(PublishRefused):
        await vercel.publisher.make_live("dpl_1", "bee-1")


async def test_a_store_never_receives_the_token() -> None:
    vercel = Vercel(**{"GET /products": (200, {})})
    assert (await vercel.publisher.visit("https://bee-1.vercel.app", "/products"))[0] == 200
    [request] = vercel.requests
    assert "authorization" not in request.headers and "teamId" not in str(request.url)


@pytest.mark.parametrize(
    "missing", [{"vercel_token": ""}, {"public_api_url": "http://127.0.0.1:8000"}]
)
async def test_vercel_needs_its_settings(missing: dict[str, str]) -> None:
    given = {"vercel_token": "t", "public_api_url": "https://api.example", **missing}
    settings = Settings(**BASE, deployment_provider="vercel", **given)
    with pytest.raises(ValueError, match=r"VERCEL_TOKEN|PUBLIC_API_URL"):
        async with open_publisher(settings):
            pass


def test_nothing_pretends_in_production() -> None:
    real: dict[str, Any] = {
        "app_env": "production",
        "coding_model_provider": "kaggle",
        "marketplace_provider": "apish",
        "image_model_provider": "off",
    }
    with pytest.raises(ValidationError, match="DEPLOYMENT_PROVIDER"):
        Settings(**BASE, **real)
