"""Publishes stores with Vercel (https://vercel.com/docs/rest-api).

Tried with a real account on 2026-12-24 (experiments/vercel).

A new build gets only an address of its own. Vercel would also show a project's first build at the
project's usual address before it is tested, so that is turned off.
Going live means moving the store's public address to a build that passed its test.
"""

import base64
from typing import Any
from uuid import UUID

import httpx

from store_builder.deployments.base import Built, PublishRefused, PublishUnavailable, Release

ADDRESS = "https://api.vercel.com"
ENDING = ".vercel.app"
STATES = {"READY": "ready", "ERROR": "failed", "CANCELED": "failed", "BLOCKED": "failed"}
REFUSALS = {401: "publish_access", 403: "publish_access", 402: "publish_account"}
MOST_PAGE = 5_000_000  # bytes
Json = dict[str, Any]


class VercelPublisher:
    name = "vercel"

    def __init__(
        self, token: str, team_id: str = "", transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        if not token:
            raise ValueError("VERCEL_TOKEN is missing")
        self._client = httpx.AsyncClient(
            base_url=ADDRESS,
            headers={"Authorization": f"Bearer {token}"},
            params={"teamId": team_id} if team_id else {},
            transport=transport,
            timeout=60,
            follow_redirects=False,  # the token must not follow to another address
        )
        # Pages of a store are opened without the token.
        self._visitor = httpx.AsyncClient(transport=transport, timeout=30, follow_redirects=False)

    async def close(self) -> None:
        await self._client.aclose()
        await self._visitor.aclose()

    async def _ask(
        self, method: str, path: str, body: Any = None, *, also: tuple[int, ...] = (), **query: str
    ) -> tuple[int, Json]:
        """Sends one request. `also` are other answers than success that the caller expects."""
        try:
            response = await self._client.request(method, path, json=body, params=query)
        except httpx.HTTPError as problem:
            raise PublishUnavailable(type(problem).__name__) from problem
        status = response.status_code
        if status not in (200, 201, *also):
            if status == 429 or status >= 500:
                raise PublishUnavailable(f"status {status}")
            raise PublishRefused(REFUSALS.get(status, "publish_refused"), f"status {status}")
        try:
            answer = response.json()
        except ValueError as problem:
            raise PublishUnavailable("unknown answer") from problem
        return status, answer if isinstance(answer, dict) else {}

    async def find(self, project: str, deployment_id: UUID) -> Built | None:
        query = {"app": project, "meta-deployment": deployment_id.hex, "limit": "5"}
        _, answer = await self._ask("GET", "/v7/deployments", None, also=(), **query)
        for found in answer.get("deployments") or []:
            # Checked again, in case the filter was ignored.
            if (found.get("meta") or {}).get("deployment") == deployment_id.hex:
                return await self.read(str(found.get("uid") or found.get("id")))
        return None

    async def create(self, release: Release) -> Built:
        project = release.project
        # No sign-in page in front of the store. It is not told to anyone until it is live.
        wanted = {
            "name": project,
            "framework": "nextjs",
            "ssoProtection": None,
            "enablePreviewFeedback": False,  # no Vercel toolbar on top of the store
        }
        await self._ask("POST", "/v11/projects", wanted, also=(409,))  # 409: it exists already
        never = {"autoAssignCustomDomains": False}
        _, changed = await self._ask("PATCH", f"/v9/projects/{project}", never)
        if changed.get("autoAssignCustomDomains") is not False:
            raise PublishRefused("publish_refused", "a new build could become public untested")
        values = [
            {"key": key, "value": value, "type": "plain", "target": ["preview", "production"]}
            for key, value in release.settings.items()
        ]
        _, saved = await self._ask("POST", f"/v10/projects/{project}/env", values, upsert="true")
        if saved.get("failed"):  # it answers "created" even when it saved nothing
            raise PublishRefused("publish_refused", "the settings were not saved")
        files = [
            {"file": path, "data": base64.b64encode(content).decode(), "encoding": "base64"}
            for path, content in release.files.items()
        ]
        body = {
            "name": project,
            "project": project,
            "files": files,
            "meta": {"deployment": release.deployment_id.hex},
            "projectSettings": {"framework": "nextjs"},
        }
        _, answer = await self._ask("POST", "/v13/deployments", body, forceNew="1")
        return _built(answer)

    async def read(self, built_id: str) -> Built:
        _, answer = await self._ask("GET", f"/v13/deployments/{built_id}")
        return _built(answer)

    async def make_live(self, built_id: str, name: str) -> str:
        host = name + ENDING
        status, _ = await self._ask(
            "POST", f"/v2/deployments/{built_id}/aliases", {"alias": host}, also=(409,)
        )
        if status == 409:  # it is ours already, or it belongs to somebody else
            _, alias = await self._ask("GET", f"/v4/aliases/{host}")
            if alias.get("deploymentId") != built_id:
                raise PublishRefused("publish_refused", "the address is taken")
        return f"https://{host}"

    async def visit(self, address: str, path: str) -> tuple[int, str]:
        try:
            response = await self._visitor.get(address + path)
        except httpx.HTTPError as problem:
            raise PublishUnavailable(type(problem).__name__) from problem
        return response.status_code, response.text[:MOST_PAGE]


def _built(answer: Json) -> Built:
    built_id, host = answer.get("id"), answer.get("url")
    if not isinstance(built_id, str) or not isinstance(host, str) or not host.endswith(ENDING):
        raise PublishUnavailable("unknown answer")
    state = STATES.get(str(answer.get("readyState")), "building")
    reason = f"{answer.get('errorCode') or ''} {answer.get('errorMessage') or ''}".strip()
    if state == "ready":
        return Built(built_id, f"https://{host}", "ready")
    if state == "failed":
        return Built(built_id, f"https://{host}", "failed", reason[:300])
    return Built(built_id, f"https://{host}", "building")
