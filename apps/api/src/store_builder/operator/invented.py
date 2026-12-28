"""Fills the test copy with an invented owner and a published store (006, FR-530).

Run it in the terminal of store-copy-api: python -m store_builder.operator.invented
It does everything through the API, as a person would, so it also shows that a new version works.
Each time it makes one more owner. The store goes online only if a place is free.

It refuses to run anywhere but on the test copy, and also there if it finds a real person.
"""

import asyncio
import secrets
import time
from typing import Any
from uuid import uuid4

import httpx

from store_builder.core.config import Settings, get_settings
from store_builder.core.database import AccessData, TrustData, connect
from store_builder.operator.command import invite, link

HERE = "http://127.0.0.1:8000"
API = "/api/v1"
LONGEST = 10 * 60.0  # seconds for one piece of work
PAUSE = 2.0
INVENTED = "@example.com"  # nobody can ever have such an address
BRIEF = {
    "description": "Hand-poured candles made from beeswax. This business is invented.",
    "category": "Candles",
    "target_customers": "People who like natural homes",
    "business_name": "Bee & Co",
    "currency": "USD",
}
CONTACT = {"name": "Invented Person", "email": "bee@example.com", "phone": "", "whatsapp": False}


class Stopped(Exception):
    """The text says what did not work."""


def refuse(settings: Settings, people: list[str]) -> None:
    """Raises Stopped unless this is the test copy, with invented people only."""
    if settings.test_copy != "on":
        raise Stopped("This is not the test copy, so nothing was done.")
    known = settings.operator_account.strip().lower()
    if any(one.lower() != known and not one.lower().endswith(INVENTED) for one in people):
        raise Stopped("There is a real person in this database, so nothing was done.")


class Person:
    """Uses the API like the website does."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self._client = client
        self._headers = {"Origin": settings.workspace_origin}

    async def ask(self, method: str, path: str, body: Any = None) -> Any:
        answer = await self._client.request(
            method, API + path, json=body, headers=self._headers, timeout=60
        )
        if answer.is_error:
            raise Stopped(f"{method} {path} answered {answer.status_code}: {answer.text[:300]}")
        # The cookie is only for safe connections, and in here there is none.
        cookies = [one.partition(";")[0] for one in answer.headers.get_list("set-cookie")]
        if cookies:
            self._headers["Cookie"] = "; ".join(cookies)
        return answer.json() if answer.content else None

    async def wait(self, path: str, job_id: str, until: str) -> None:
        """Until the work has ended well, or waits for a person."""
        end = time.monotonic() + LONGEST
        while time.monotonic() < end:
            [job] = [one for one in await self.ask("GET", f"{path}/jobs") if one["id"] == job_id]
            if until in (job["status"], job["waiting_for"]):
                return
            if job["status"] in ("succeeded", "failed", "cancelled"):
                raise Stopped(f"{job['kind']} ended with {job['status']}: {job['error']}")
            await asyncio.sleep(PAUSE)
        raise Stopped(f"{path} took more than {LONGEST / 60:.0f} minutes")


async def make_store(person: Person, say: Any = print) -> str:
    """From the brief to a store that is online. Returns its address."""
    ask = person.ask
    path = f"/workspaces/{(await ask('POST', '/workspaces', {'name': 'Bee & Co'}))['id']}"
    await ask("PUT", f"{path}/brief", BRIEF)
    await ask("PUT", f"{path}/contact", CONTACT)
    await ask("POST", f"{path}/brief/submit")

    job = (await ask("POST", f"{path}/jobs", {"kind": "create_store"}))["id"]
    await person.wait(path, job, "answer_questions")
    await ask("POST", f"{path}/jobs/{job}/answers", {"answers": ["Kenya", "20"]})
    await person.wait(path, job, "confirm_business")
    plan = await ask("GET", f"{path}/brief/summary")
    await ask("POST", f"{path}/brief/summary/confirm", {"revision": plan["revision"]})
    await person.wait(path, job, "succeeded")
    say("The brand and the products are ready.")

    brand = await ask("GET", f"{path}/brand")
    await ask("POST", f"{path}/brand/approve", {"revision": brand["revision"]})
    catalog = await ask("GET", f"{path}/products")
    await ask("POST", f"{path}/catalog/approve", {"version": catalog["version"]})
    job = (await ask("POST", f"{path}/jobs", {"kind": "build_store"}))["id"]
    await person.wait(path, job, "succeeded")
    say("The store is built.")

    [newest, *_] = await ask("GET", f"{path}/versions")
    job = (await ask("POST", f"{path}/versions/{newest['id']}/deploy"))["job_id"]
    await person.wait(path, job, "succeeded")
    address: str = (await ask("GET", f"{path}/deployments"))["url"]
    return address


async def main() -> None:
    settings = get_settings()
    client = connect(settings.mongodb_uri.get_secret_value())
    try:
        database = client[settings.mongodb_database]
        refuse(settings, await TrustData(database).people(None))
        access = AccessData(database)
        email, password = f"owner-{uuid4().hex[:8]}{INVENTED}", secrets.token_urlsafe(12)
        invitation = await invite(access, settings, email)
        async with httpx.AsyncClient(base_url=HERE) as visitor:
            person = Person(settings, visitor)
            account = {"email": email, "password": password}
            key = invitation.partition("#")[2]
            await person.ask("POST", "/auth/register", {**account, "invite": key})
            confirm = await link(access, settings, email, "confirm")
            await person.ask("POST", "/auth/links", {"key": confirm.partition("#")[2]})
            print(f"Invented owner: {email}\nPassword, only for this copy: {password}")
            print(f"The store is online: {await make_store(person)}")
    finally:
        await client.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Stopped as problem:
        raise SystemExit(f"Stopped. {problem}") from None
