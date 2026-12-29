"""The test copy: like the real website, but apart from it (006, FR-530)."""

import asyncio
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest

from store_builder.core.config import Settings
from store_builder.operator.invented import Person, Stopped, make_store, refuse

ROOT = Path(__file__).resolve().parents[4]
COPY = ROOT / "infra" / "copy"
REAL = (ROOT / "infra" / "server" / "compose.yaml").read_text("utf-8")


def load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"copy_{name}", COPY / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def settings(**more: Any) -> Settings:
    given: dict[str, Any] = {
        "_env_file": None,
        "app_env": "production",
        "mongodb_uri": "mongodb://x",
        "test_copy": "on",
        "workspace_origin": "https://copy.store.example",
        "preview_origin": "https://preview.copy.store.example",
        "shops_origin": "https://shops.copy.store.example",
        "preview_signing_secret": "x" * 32,
        "deployment_provider": "server",
        "sandbox_runtime": "runsc",
        "operator_account": "Boss@real.example",
    }
    return Settings(**{**given, **more})


def test_the_file_is_made_from_the_real_one() -> None:
    made = load("make").make(REAL)
    assert (COPY / "compose.yaml").read_text("utf-8") == made, "Run: python infra/copy/make.py"


def test_nothing_is_there_twice() -> None:
    """The web server and Docker know programs by name, so the same one would mix both up."""
    copy = (COPY / "compose.yaml").read_text("utf-8")
    name = re.compile(r"traefik\.(?:http|tcp)\.(?:routers|services|middlewares)\.([\w-]+)")
    service = re.compile(r"^  (store-[\w-]+):$", re.MULTILINE)
    for pattern in (name, service):
        mine, real = set(pattern.findall(copy)), set(pattern.findall(REAL))
        assert mine and real and not mine & real
    ours = copy.replace("ghcr.io/ayuubabdi000/store-builder-", "")
    assert "store-builder-" not in ours
    for word in (
        "CODING_MODEL_TOKEN",
        "IMAGE_MODEL_TOKEN",
        "MARKETPLACE_TOKEN",
        "MAIL_PASSWORD",
        "CHAINPAYMENTS_API_KEY",
        "CHAINPAYMENTS_WEBHOOK_SECRET",
        "HOSTINGER_TOKEN",
    ):
        assert word in REAL and word not in copy, word
    assert "backup.sh" not in copy
    assert 'HOSTING_PROVIDER: "off"' in copy  # it never sees the account of the real servers


def test_settings_are_new_and_hold_no_key() -> None:
    make = load("make_settings").settings
    first, second = (make("copy.store.example", "a@example.com") for _ in range(2))
    assert all(first[name] != second[name] for name in first if "PASSWORD" in name)
    assert not [name for name in first if "MODEL" in name or "MARKETPLACE" in name]


def test_only_the_copy_may_invent() -> None:
    assert settings().coding_model_provider == "stand_in"
    for wrong in ({"test_copy": "off"}, {"workspace_origin": "https://store.example"}):
        with pytest.raises(ValueError, match=r"CODING_MODEL_PROVIDER|TEST_COPY"):
            settings(**wrong)
    with pytest.raises(ValueError, match="SANDBOX_RUNTIME"):
        settings(sandbox_runtime="")  # the wall around stores is as strong as on the real one


def test_it_refuses_real_people() -> None:
    refuse(settings(), ["boss@real.example", "owner-1@example.com"])
    with pytest.raises(Stopped, match="real person"):
        refuse(settings(), ["amina@somewhere.example"])
    real = Settings(_env_file=None, app_env="test", mongodb_uri="mongodb://x")
    with pytest.raises(Stopped, match="not the test copy"):
        refuse(real, [])


def test_a_failed_step_says_which(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        if request.url.path.endswith("/submit"):
            return httpx.Response(409, json={"error": {"code": "no"}})
        cookie = {"Set-Cookie": "__Host-sb_session=abc; Secure; Path=/"}
        return httpx.Response(200, json={"id": "one"}, headers=cookie)

    async def go() -> None:
        transport = httpx.MockTransport(answer)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as client:
            await make_store(Person(settings(), client), lambda _: None)

    with pytest.raises(Stopped, match="submit answered 409"):
        asyncio.run(go())
    assert asked[1].headers["cookie"] == "__Host-sb_session=abc"
    assert asked[0].headers["origin"] == "https://copy.store.example"
    assert json.loads(asked[0].content) == {"name": "Bee & Co"}
