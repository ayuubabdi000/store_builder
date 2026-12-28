"""The invented payment page, which production can never have (007, NFR-604)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.app import create_app
from store_builder.core.config import Settings
from tests.conftest import APP_URI, ORIGIN
from tests.integration.test_operator import boss, inside, owner, secret
from tests.paying import Paying
from tests.shop import NAME


@pytest.fixture
def app() -> FastAPI:
    given = {"app_env": "test", "mongodb_uri": APP_URI, "mongodb_database": NAME}
    return create_app(
        Settings(_env_file=None, workspace_origin=ORIGIN, payment_provider="pretend", **given)
    )


@pytest.mark.parametrize(
    ("press", "state", "plan"),
    [("paid", None, "runs"), ("less", "short", "none"), ("late", "unclear", "none"),
     ("nothing", "ended", "none"), ("something", "open", "none")],
)  # fmt: skip
def test_each_button(
    app: FastAPI, client: TestClient, inside, owner, press: str, state: str | None, plan: str
) -> None:  # fmt: skip
    pretended = app.state.payments
    paying = Paying(app, client, inside, owner)
    app.state.settings.payment_provider, app.state.payments = "pretend", pretended
    started = paying.start(paying.plan())
    assert started.status_code == 201, started.text
    path = started.json()["checkout"]["url"].removeprefix(ORIGIN)
    page = client.get(path)
    assert "No money moves here" in page.text and "9.99 usdt on tron" in page.text
    sent = client.post(path, content=f"press={press}", follow_redirects=False)
    assert sent.headers["location"] == f"{ORIGIN}/account/plan"
    paying.work()
    now = paying.seen()
    assert (now["state"], (now["checkout"] or {}).get("state")) == (plan, state)


def test_it_is_not_there_otherwise() -> None:
    given = {"app_env": "test", "mongodb_uri": APP_URI, "mongodb_database": NAME}
    usual = create_app(Settings(_env_file=None, workspace_origin=ORIGIN, **given))
    assert not [one for one in usual.routes if "pretend" in getattr(one, "path", "")]
