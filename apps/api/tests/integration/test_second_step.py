"""A code when signing in, spare codes, and where somebody is signed in (006, FR-507, FR-508)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

import io
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from store_builder.auth import second
from store_builder.auth.service import device
from store_builder.core.database import AccessData, AccountData
from store_builder.operator.command import second_step_off
from store_builder.operator.proof import STEP, code_at
from tests.integration.test_accounts import (
    AUTH,
    EMAIL,
    NEW,
    PASSWORD,
    amina,
    browser,
    post,
    sign_in,
    use,
)
from tests.integration.test_operator import OP, boss, inside, secret
from tests.letters import Mailbox
from tests.shop import API

STEPS = f"{API}/account/second-step"
HERE = {"email": EMAIL, "password": PASSWORD}


@pytest.fixture(autouse=True)
def half(app: FastAPI) -> None:
    app.state.settings.account_secret = SecretStr("only-for-tests-" * 3)


def code_of(answer: Any) -> str:
    return answer.json()["error"]["code"]


def begin(client: TestClient) -> str:
    made = client.post(STEPS, json={"password": PASSWORD})
    assert made.status_code == 200, made.text
    return made.json()["key"]


def switch_on(client: TestClient) -> tuple[str, list[str]]:
    """Uses the code of the moment before, so that the present one is still free."""
    key = begin(client)
    done = client.post(f"{STEPS}/confirm", json={"code": code_at(key, time.time() - STEP)})
    assert done.status_code == 200, done.text
    return key, done.json()["codes"]


def ticket(client: TestClient, password: str = PASSWORD) -> str:
    answer = client.post(f"{AUTH}/sign-in", json={"email": EMAIL, "password": password})
    assert answer.status_code == 202 and "set-cookie" not in answer.headers
    assert set(answer.json()) == {"ticket"}
    return answer.json()["ticket"]


def finish(client: TestClient, given: str, code: str) -> Any:
    return client.post(f"{AUTH}/second", json={"ticket": given, "code": code})


def free_tries(post: Mailbox) -> None:
    async def clear() -> None:
        await post.db["rate_limits"].delete_many({})

    post.call(clear)


def test_switching_it_on(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    phone = browser(app, amina)
    assert sign_in(phone) == 200
    assert amina.post(STEPS, json={"password": "wrong password"}).status_code == 403
    made = amina.post(STEPS, json={"password": PASSWORD}).json()
    assert len(made["key"]) == 16 and made["key"].isalnum()
    assert made["link"].startswith("otpauth://totp/Store%20Builder%3Aamina%40example.com?secret=")
    # Not on before the first right code. So nobody locks themselves out by accident.
    assert amina.get(STEPS).json() == {"offered": True, "on_since": None, "spare_left": 0}
    assert sign_in(browser(app, amina)) == 200
    wrong = amina.post(f"{STEPS}/confirm", json={"code": "000000"})
    assert wrong.status_code == 403 and code_of(wrong) == "wrong_code"
    _, codes = switch_on(amina)
    assert len(set(codes)) == 8 and all(len(one) == 9 for one in codes)
    state = amina.get(STEPS).json()
    assert state["on_since"] and state["spare_left"] == 8
    assert code_of(amina.post(STEPS, json={"password": PASSWORD})) == "already_on"
    # Whoever was in with only the password is out. This device stays.
    assert phone.get(f"{AUTH}/me").status_code == 401
    assert amina.get(f"{AUTH}/me").status_code == 200
    assert post.letters(EMAIL)[-1]["subject"] == "Your second step is on"


def test_signing_in(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    key, codes = switch_on(amina)
    phone = browser(app, amina)
    given = ticket(phone)
    assert phone.get(f"{AUTH}/me").status_code == 401
    assert finish(phone, given, "123456").status_code == 401
    now = code_at(key, time.time())
    assert finish(phone, given, f"{now[:3]} {now[3:]}").status_code == 200
    assert phone.get(f"{AUTH}/me").json()["email"] == EMAIL
    # Each code works once, and the one before it never again.
    other = browser(app, amina)
    assert finish(other, ticket(other), now).status_code == 401
    assert finish(other, ticket(other), code_at(key, time.time() - STEP)).status_code == 401
    free_tries(post)
    # A spare code too, also in capital letters and without its line.
    assert finish(other, ticket(other), codes[0].replace("-", "").upper()).status_code == 200
    free_tries(post)
    third = browser(app, amina)
    assert finish(third, ticket(third), codes[0]).status_code == 401
    assert amina.get(STEPS).json()["spare_left"] == 7


def test_the_clocks_may_differ(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    key, _ = switch_on(amina)
    phone = browser(app, amina)
    assert finish(phone, ticket(phone), code_at(key, time.time() + 4 * STEP)).status_code == 401
    assert finish(phone, ticket(phone), code_at(key, time.time() + STEP)).status_code == 200


def test_guessing(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    key, _ = switch_on(amina)
    free_tries(post)
    phone = browser(app, amina)
    given = ticket(phone)
    answers = [finish(phone, given, f"{n:06}").status_code for n in range(6)]
    assert answers == [401] * 5 + [429]
    assert finish(phone, given, code_at(key, time.time())).status_code == 429


def test_tickets(app: FastAPI, amina: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _, codes = switch_on(amina)
    phone = browser(app, amina)
    given = ticket(phone)
    user, until, seal = given.split(".")
    for wrong in (
        "", "x", "a.b.c", f"{user}.{int(until) + 900}.{seal}", f"{user}.{until}.", f"é.{seal}",
        f"{'0' * 32}.{until}.{seal}",
    ):  # fmt: skip
        answer = finish(phone, wrong, codes[0])
        assert answer.status_code in (401, 422), wrong
        assert phone.get(f"{AUTH}/me").status_code == 401
    later = time.time() + 301
    monkeypatch.setattr(second.time, "time", lambda: later)
    over = finish(phone, given, codes[0])
    assert over.status_code == 401 and code_of(over) == "sign_in_again"


def test_a_new_password_is_no_way_around(app: FastAPI, amina: TestClient, post: Mailbox) -> None:
    switch_on(amina)
    thief = browser(app, amina)
    assert thief.post(f"{AUTH}/forgot", json={"email": EMAIL}).status_code == 202
    changed = use(thief, post.key(EMAIL), password=NEW)
    assert changed.status_code == 200 and thief.get(f"{AUTH}/me").status_code == 401
    ticket(thief, NEW)
    assert thief.get(f"{AUTH}/me").status_code == 401


def test_what_needs_a_code(amina: TestClient, post: Mailbox) -> None:
    _, codes = switch_on(amina)
    move = {"email": "new@example.com", "password": PASSWORD}
    assert code_of(amina.post(f"{API}/account/email", json=move)) == "wrong_code"
    assert amina.post(f"{API}/account/email", json={**move, "code": codes[0]}).status_code == 202
    only = {"password": PASSWORD, "code": "nothing"}
    assert amina.post(f"{STEPS}/spare", json=only).status_code == 403
    assert amina.request("DELETE", STEPS, json=only).status_code == 403
    bad = {"password": "wrong password", "code": codes[1]}
    assert amina.request("DELETE", STEPS, json=bad).status_code == 403
    free_tries(post)
    made = amina.post(f"{STEPS}/spare", json={"password": PASSWORD, "code": codes[1]})
    fresh = made.json()["codes"]
    assert len(fresh) == 8 and not set(fresh) & set(codes)
    old = {"password": PASSWORD, "code": codes[2]}
    assert amina.request("DELETE", STEPS, json=old).status_code == 403
    off = amina.request("DELETE", STEPS, json={"password": PASSWORD, "code": fresh[0]})
    assert off.status_code == 204
    assert amina.get(STEPS).json()["on_since"] is None
    assert amina.post(f"{AUTH}/sign-in", json=HERE).status_code == 200
    subjects = [one["subject"] for one in post.letters(EMAIL)]
    assert subjects[-2:] == ["You have new spare codes", "Your second step is off"]


def test_without_or_with_another_setting(app: FastAPI, amina: TestClient) -> None:
    key, codes = switch_on(amina)
    phone = browser(app, amina)
    for value in ("", "another-one-for-tests-" * 2):
        app.state.settings.account_secret = SecretStr(value)
        # It never opens by itself. The operator can switch it off.
        given = ticket(phone)
        for code in (code_at(key, time.time()), codes[0]):
            assert finish(phone, given, code).status_code == 401
    app.state.settings.account_secret = SecretStr("")
    other = {"email": "yusuf@example.com", "password": PASSWORD}
    assert phone.post(f"{AUTH}/register", json=other).status_code == 201
    assert phone.get(STEPS).json()["offered"] is False
    assert code_of(phone.post(STEPS, json={"password": PASSWORD})) == "not_offered"


def test_the_operator_helps(app: FastAPI, amina: TestClient, post: Mailbox, inside: Any) -> None:
    listed = inside.client.get(f"{OP}/accounts").json()["accounts"]
    [found] = [one for one in listed if one["email"] == EMAIL]
    path = f"{OP}/accounts/{found['id']}/second-step/remove"
    assert code_of(inside.post(path, {"reason": "Lost the phone"})) == "not_on"
    switch_on(amina)
    seen = inside.client.get(f"{OP}/accounts/{found['id']}").json()
    assert isinstance(seen["second_step"], str)  # only since when
    assert inside.post(path, {"reason": ""}).status_code == 422
    assert inside.post(path, {"reason": "Lost the phone"}).status_code == 204
    assert sign_in(browser(app, amina)) == 200
    assert post.letters(EMAIL)[-1]["subject"] == "Your second step was removed"

    # Also from the command line, for the operator's own account.
    switch_on(amina)

    async def command() -> str:
        return await second_step_off(AccessData(post.db), AccountData(post.db), EMAIL, "New one")

    assert "It is off" in post.call(command)
    assert sign_in(browser(app, amina)) == 200

    async def noted() -> int:
        return await post.db["operator_log"].count_documents({"action": "second_step_removed"})

    assert post.call(noted) == 2


def test_nothing_secret_is_kept(amina: TestClient, post: Mailbox, caplog: Any) -> None:
    key, codes = switch_on(amina)

    async def all_of_it() -> str:
        found = [await post.db[name].find().to_list() for name in ("users", "messages", "events")]
        return repr(found)

    everything = post.call(all_of_it) + caplog.text + repr(post.letters(EMAIL))
    for one in (key, *codes, *(code.replace("-", "") for code in codes)):
        assert one not in everything


def test_devices(app: FastAPI, amina: TestClient) -> None:
    agent = "Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit Chrome/126.0 Mobile Safari/537.36"
    phone = browser(app, amina)
    phone.headers["User-Agent"] = agent
    assert sign_in(phone) == 200
    listed = amina.get(f"{API}/account/sessions").json()
    assert [(one["about"], one["here"]) for one in listed] == [
        ("Chrome on Android", False), ("Another browser", True),
    ]  # fmt: skip
    assert "Pixel" not in str(listed) and "token" not in str(listed)
    assert listed[1]["seen_on"] and listed[1]["seen_on"].endswith("00:00:00Z")
    # Nobody ends or sees the devices of others.
    other = browser(app, amina)
    new = {"email": "yusuf@example.com", "password": PASSWORD}
    assert other.post(f"{AUTH}/register", json=new).status_code == 201
    assert len(other.get(f"{API}/account/sessions").json()) == 1
    path = f"{API}/account/sessions/{listed[0]['id']}"
    assert other.delete(path).status_code == 404
    assert phone.get(f"{AUTH}/me").status_code == 200
    assert amina.delete(path).status_code == 204
    assert phone.get(f"{AUTH}/me").status_code == 401
    assert amina.delete(path).status_code == 404


def test_names_of_devices() -> None:
    known = {
        "Edge on Windows": "(Windows NT 10.0) AppleWebKit Chrome/126 Safari/537 Edg/126",
        "Safari on iPhone": "(iPhone; CPU iPhone OS 17_5 like Mac OS X) Version/17.5 Safari",
        "Firefox on Linux": "(X11; Linux x86_64; rv:127.0) Gecko Firefox/127.0",
        "Another browser": "",
    }
    assert {name: device(agent) for name, agent in known.items()} == {name: name for name in known}


def test_the_download_has_no_codes(amina: TestClient) -> None:
    begin(amina)
    for on in (False, True):
        if on:
            switch_on(amina)
        got = amina.post(f"{API}/account/download", json={"password": PASSWORD})
        assert got.status_code == 200
        with zipfile.ZipFile(io.BytesIO(got.content)) as file:
            data = file.read("data.json").decode()
            page = file.read("index.html").decode()
        assert ("second_step" in data) is on
        for hidden in ("number", "spare", "last_step", "on_since"):
            assert f'"{hidden}"' not in data and hidden not in page
