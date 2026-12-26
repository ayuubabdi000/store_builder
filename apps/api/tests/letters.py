"""Reads the messages that Store Builder would send, and the links in them."""

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from store_builder.core.database import AccessData
from store_builder.mail.pretend import PretendMail
from store_builder.mail.sending import send_next


class Mailbox:
    def __init__(self, app: FastAPI, client: TestClient, folder: Path) -> None:
        self.app, self.client, self.folder = app, client, folder
        self.mail: Any = PretendMail(folder)

    @property
    def db(self) -> Any:
        return self.app.state.mongo[self.app.state.settings.mongodb_database]

    def call(self, function: Any, *args: Any) -> Any:
        assert self.client.portal
        return self.client.portal.call(function, *args)

    def deliver(self) -> int:
        """Lets the worker send everything that waits. Returns how many it looked at."""

        async def go() -> int:
            done = 0
            origin = self.app.state.settings.workspace_origin
            while await send_next(AccessData(self.db), self.mail, origin):
                done += 1
            return done

        return self.call(go)

    def letters(self, to: str) -> list[dict[str, str]]:
        """The oldest first."""
        self.deliver()
        files = sorted(self.folder.glob("*.json"))
        found = [json.loads(file.read_text("utf-8")) for file in files]
        return [one for one in found if one["to"] == to]

    def key(self, to: str) -> str:
        """The secret part of the newest link."""
        return key_in(self.letters(to)[-1]["text"])


def key_in(text: str) -> str:
    [word] = [word for word in text.split() if "/link#" in word]
    return word.partition("#")[2]
