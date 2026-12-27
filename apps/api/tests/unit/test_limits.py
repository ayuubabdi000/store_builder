"""Limits on reading the public catalog."""

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from store_builder.core import limits
from store_builder.core.errors import install_error_handlers
from store_builder.core.limits import WINDOW, Counter, limit_visits, visitor_of


def test_counts_start_again_every_minute() -> None:
    now = [0.0]
    counter = Counter(lambda: now[0])
    assert [counter.allows("a", 2) for _ in range(3)] == [True, True, False]
    assert counter.allows("b", 2)
    now[0] = WINDOW
    assert counter.allows("a", 2)


def test_a_client_and_a_store_have_their_own_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "MOST_PER_CLIENT", 5)
    monkeypatch.setattr(limits, "MOST_PER_STORE", 3)
    app = FastAPI()
    app.state.visits = Counter(lambda: 0.0)
    install_error_handlers(app)

    @app.get("/{public_id}", dependencies=[Depends(limit_visits)])
    async def read(public_id: str) -> str:
        return public_id

    one, two = TestClient(app, client=("10.0.0.1", 1)), TestClient(app, client=("10.0.0.2", 1))
    assert [one.get("/shop").status_code for _ in range(4)] == [200, 200, 200, 429]
    assert one.get("/other").status_code == 200  # another store still works
    assert one.get("/other").status_code == 429  # until this visitor has had enough
    assert two.get("/other").status_code == 200
    assert two.get("/shop").json()["error"]["code"] == "too_many_visits"


@pytest.mark.parametrize(
    ("named", "visitor"),
    [
        ("8.8.8.8", "8.8.8.8"),
        ("6.6.6.6, 8.8.8.8", "8.8.8.8"),  # only the last one is from our own web server
        ("::ffff:8.8.8.8", "8.8.8.8"),
        # One home or phone has a whole network of these.
        ("2606:4700:1:2:aaaa::1", "2606:4700:1:2::"),
        ("2606:4700:1:2:bbbb::9", "2606:4700:1:2::"),
        # The address of our own web server stands for everybody, and so for nobody.
        ("172.18.0.5", None),
        ("10.0.0.7", None),
        ("127.0.0.1", None),
        ("nonsense", None),
        ("", None),
    ],
)
def test_who_a_visitor_is(named: str, visitor: str | None) -> None:
    headers = [(b"x-forwarded-for", named.encode())] if named else []
    assert visitor_of(Request({"type": "http", "headers": headers})) == visitor
