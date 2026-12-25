"""Which files a store's own design may change (FR-026, AX-10).

Everything is refused unless it is listed. This is checked before the Code Agent writes a file,
and again by comparing the finished store with the one it started from.
"""

import re
from collections.abc import Mapping

FOLDERS = ("src/components", "src/sections", "src/styles")
# Plain letters only, so that nothing can look like another name. No part may start with a dot.
EDITABLE = re.compile(
    r"src/(?:components|sections|styles)(?:/[A-Za-z0-9_-][A-Za-z0-9_-]*)*"
    r"/[A-Za-z0-9_-]+(?:\.module)?\.(?:tsx|ts|css)"
)
MOST_FILES = 20
MOST_BYTES = 200_000


class PolicyError(Exception):
    """A protected file is different. The text says which one."""


def path_problem(path: str) -> str | None:
    if len(path) <= 120 and EDITABLE.fullmatch(path):
        return None
    folders = ", ".join(FOLDERS)
    return f"{path[:120]!r} may not be changed. Only .tsx, .ts, and .css files in {folders} may."


def size_problems(files: Mapping[str, str]) -> list[str]:
    problems = []
    if len(files) > MOST_FILES:
        problems.append(f"files: change at most {MOST_FILES} files.")
    if sum(len(text.encode()) for text in files.values()) > MOST_BYTES:
        problems.append(f"files: use at most {MOST_BYTES} bytes together.")
    return problems


def check_final(before: Mapping[str, bytes], after: Mapping[str, bytes]) -> None:
    """Raises PolicyError unless only design files changed, and none is gone."""
    for path in sorted(before.keys() | after.keys()):
        if before.get(path) != after.get(path) and (path not in after or path_problem(path)):
            raise PolicyError(f"a store may not change {path}")
