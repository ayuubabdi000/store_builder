"""Looks at Store Builder from outside, and sends one alarm when something has stopped.

It must not run on the server that it watches: a server that is off cannot call for help (FR-316).
It needs nothing but Python. Start it every few minutes, with these settings:

WATCH_STATUS       https://api.store.example/status
WATCH_PAGES        other addresses that must open, with spaces between them
WATCH_KEY          only for a private receiver: shows which part has stopped
GITHUB_REPOSITORY, GITHUB_TOKEN, and WATCH_TELL (a GitHub name) for the only receiver so far
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, Protocol

AGAIN = 60  # seconds until the second look. One bad answer alone is no alarm.
KNOWN = {
    "database", "worker", "shops", "stores", "previews", "backup", "space",
    "text", "pictures", "search", "mail", "mail_setting", "mail_amount", "mail_silent", "sign_up", "payments",
    "credits", "hosting", "servers", "orders", "renewals",
}  # fmt: skip
Fetch = Callable[[str, dict[str, str]], tuple[int, bytes]]
Ask = Callable[..., Any]


class Receiver(Protocol):
    def is_open(self) -> bool:
        """Whether an alarm was sent that is not over yet."""

    def alarm(self, troubles: list[str]) -> None: ...

    def over(self) -> None: ...


def fetch(address: str, headers: dict[str, str]) -> tuple[int, bytes]:
    request = urllib.request.Request(  # noqa: S310 (main allows only https)
        address, headers={"User-Agent": "watcher", **headers}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:  # noqa: S310
            return answer.status, answer.read(100_000)
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read(100_000)


def look(status: str, pages: list[str], key: str = "", ask: Fetch = fetch) -> list[str]:
    """What is wrong. Empty if all is well."""
    troubles = _status(status, key, ask)
    for page in pages:
        try:
            code, _ = ask(page, {})
        except OSError:
            code = 0
        if code != 200:
            troubles.append("page")
    return troubles


def _status(address: str, key: str, ask: Fetch) -> list[str]:
    try:
        _, body = ask(address, {"X-Watch-Key": key} if key else {})
        answer = json.loads(body)
        if answer["status"] == "ok":
            return []
        parts = answer.get("parts") or ["something"]
        return [one if one in KNOWN else "something" for one in parts]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ["server"]  # no answer, or not from Store Builder


def run(
    see: Callable[[], list[str]],
    receiver: Receiver,
    wait: Callable[[], None] = lambda: time.sleep(AGAIN),
) -> None:
    """One alarm when it begins, one message when it is over, and nothing in between."""
    is_open = receiver.is_open()
    if bool(see()) == is_open:
        return
    wait()
    troubles = see()
    if bool(troubles) == is_open:
        return
    if troubles:
        receiver.alarm(troubles)
    else:
        receiver.over()


class Issues:
    """An issue in the project on GitHub, which writes an email to the person named in it.

    The project is public. So the text does not say which part has stopped, only where to look.
    """

    LABEL = "alarm"

    def __init__(self, ask: Ask, tell: str) -> None:
        self._ask, self._tell = ask, tell

    def _open(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = self._ask("GET", f"/issues?state=open&labels={self.LABEL}")
        return found

    def is_open(self) -> bool:
        return bool(self._open())

    def alarm(self, troubles: list[str]) -> None:
        body = (
            f"@{self._tell} Something in Store Builder needs you. Two looks in a row, one minute "
            "apart, were not well.\n\n"
            "**First**: open the website. If it does not open at all, look in Hostinger whether "
            "the server runs.\n\n"
            "**Then**: in Dokploy, open the terminal of the container `store-builder-api`, and run "
            "this. It says in plain words what has stopped and what to do:\n\n"
            "```bash\npython -m store_builder.health.status\n```\n\n"
            "This closes by itself when all is well again. There is no second alarm until then."
        )
        self._ask(
            "POST", "/issues",
            {"title": "Something has stopped", "body": body, "labels": [self.LABEL]},
        )  # fmt: skip

    def over(self) -> None:
        for issue in self._open():
            path = f"/issues/{issue['number']}"
            self._ask("POST", f"{path}/comments", {"body": "All is well again."})
            self._ask("PATCH", path, {"state": "closed"})


def github(repository: str, token: str) -> Ask:
    def ask(method: str, path: str, body: Any = None) -> Any:
        request = urllib.request.Request(
            f"https://api.github.com/repos/{repository}{path}",
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "watcher",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as answer:  # noqa: S310
            return json.loads(answer.read() or b"null")

    return ask


def main() -> None:
    needed = ("WATCH_STATUS", "GITHUB_REPOSITORY", "GITHUB_TOKEN", "WATCH_TELL")
    missing = [name for name in needed if not os.environ.get(name)]
    if missing:
        sys.exit("Set " + ", ".join(missing))
    pages = os.environ.get("WATCH_PAGES", "").split()
    if not all(one.startswith("https://") for one in (os.environ["WATCH_STATUS"], *pages)):
        sys.exit("Every address must begin with https://")
    receiver = Issues(
        github(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]),
        os.environ["WATCH_TELL"],
    )
    run(lambda: look(os.environ["WATCH_STATUS"], pages), receiver)
    print("looked")  # and not what it saw, because everybody can read this


if __name__ == "__main__":
    main()
