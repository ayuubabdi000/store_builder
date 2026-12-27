"""The watcher, which runs somewhere else (FR-316 to FR-318)."""

import importlib.util
import io
import json
import urllib.error
from pathlib import Path
from typing import Any

import pytest

FILE = Path(__file__).resolve().parents[4] / "infra" / "watch" / "watch.py"
spec = importlib.util.spec_from_file_location("watch", FILE)
assert spec and spec.loader
watch: Any = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)

STATUS, PAGE = "https://api.store.example/status", "https://store.example/sign-in"


class Receiver:
    def __init__(self) -> None:
        self.open, self.sent = False, []

    def is_open(self) -> bool:
        return self.open

    def alarm(self, troubles: list[str]) -> None:
        self.open = True
        self.sent.append(("alarm", troubles))

    def over(self) -> None:
        self.open = False
        self.sent.append(("over", []))


def run(receiver: Receiver, *looks: list[str]) -> int:
    """How often it looked."""
    left = list(looks)
    watch.run(lambda: left.pop(0), receiver, wait=lambda: None)
    return len(looks) - len(left)


def test_one_alarm_and_one_message_that_it_is_over() -> None:
    receiver = Receiver()
    assert run(receiver, []) == 1 and receiver.sent == []
    assert run(receiver, ["worker"], ["worker"]) == 2
    for _ in range(5):  # a lasting problem
        assert run(receiver, ["worker", "backup"]) == 1
    assert receiver.sent == [("alarm", ["worker"])]
    run(receiver, [], ["worker"])  # not sure yet
    assert receiver.open
    run(receiver, [], [])
    run(receiver, [])
    assert receiver.sent == [("alarm", ["worker"]), ("over", [])]


def test_a_short_problem_is_no_alarm() -> None:
    receiver = Receiver()
    assert run(receiver, ["worker"], []) == 2
    assert receiver.sent == []


def answers(**by_address: Any) -> Any:
    def fetch(address: str, headers: dict[str, str]) -> tuple[int, bytes]:
        found = by_address["status" if address == STATUS else "page"]
        if isinstance(found, Exception):
            raise found
        assert address != PAGE or not headers  # the key goes only to the status address
        return found

    return fetch


OK = (200, b'{"status": "ok"}')
FINE = (200, b"<html>")


@pytest.mark.parametrize(
    ("status", "page", "found"),
    [
        (OK, FINE, []),
        ((503, b'{"status": "trouble", "parts": ["worker"]}'), FINE, ["worker"]),
        ((503, b'{"status": "trouble"}'), FINE, ["something"]),
        ((502, b"Bad Gateway"), FINE, ["server"]),
        ((200, b"a parking page"), FINE, ["server"]),
        ((503, b"[]"), FINE, ["server"]),
        (OSError("no route"), OSError("no route"), ["server", "page"]),
        (OK, (404, b""), ["page"]),
        (OK, TimeoutError(), ["page"]),
    ],
)
def test_what_it_sees(status: Any, page: Any, found: list[str]) -> None:
    assert watch.look(STATUS, [PAGE], "key", answers(status=status, page=page)) == found


def test_strange_names_are_not_passed_on() -> None:
    odd = (503, json.dumps({"status": "trouble", "parts": ["worker", "a@b.example <x>"]}).encode())
    assert watch.look(STATUS, [], "", answers(status=odd)) == ["worker", "something"]


class GitHub:
    """Stands for GitHub's API."""

    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.asked: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, path: str, body: Any = None) -> Any:
        self.asked.append((method, path, body))
        if method == "GET":
            return [one for one in self.issues if one["state"] == "open"]
        if method == "POST" and path == "/issues":
            self.issues.append({**body, "number": len(self.issues) + 1, "state": "open"})
        if method == "PATCH":
            self.issues[int(path.rsplit("/", 1)[1]) - 1]["state"] = body["state"]
        return {}


def test_github_as_the_receiver() -> None:
    github = GitHub()
    receiver = watch.Issues(github, "somebody")
    run(receiver, ["worker"], ["worker"])
    run(receiver, ["worker"])
    [issue] = github.issues
    assert issue["labels"] == ["alarm"] and "@somebody" in issue["body"]
    # The project is public, so nobody else learns which part it is.
    assert "worker" not in json.dumps(issue).replace("store-builder-worker", "")
    assert "store_builder.health.status" in issue["body"]  # where the operator sees it
    run(receiver, [], [])
    assert issue["state"] == "closed" and len(github.issues) == 1
    run(receiver, ["backup"], ["backup"])
    assert len(github.issues) == 2


def test_errors_are_answers_too(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: Any, **__: Any) -> Any:
        raise urllib.error.HTTPError(STATUS, 503, "x", {}, io.BytesIO(b'{"status": "trouble"}'))  # type: ignore[arg-type]

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    assert watch.fetch(STATUS, {}) == (503, b'{"status": "trouble"}')


def test_it_needs_no_package() -> None:
    lines = FILE.read_text("utf-8").splitlines()
    used = {line.split()[1].split(".")[0] for line in lines if line.startswith(("import", "from"))}
    assert used <= {"collections", "json", "os", "sys", "time", "typing", "urllib"}
