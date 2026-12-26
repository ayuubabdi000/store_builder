"""Writes letters into a folder instead of sending them, for development and tests."""

import json
import time
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from store_builder.mail.base import Letter


class PretendMail:
    name = "pretend"

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    async def send(self, letter: Letter) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        file = self._folder / f"{time.time_ns():020d}-{uuid4().hex[:6]}.json"
        half = file.with_suffix(".new")  # so that nobody reads one that is not finished
        half.write_text(json.dumps(asdict(letter), ensure_ascii=False), "utf-8")
        half.replace(file)
