"""Lists the words on the owner pages, or how they differ from an earlier commit (FR-104).

    python tests/evaluation/page_words.py b2203e2
It reads the source, so it finds words of every state of a page. It needs nothing installed.
"""

import re
import subprocess
import sys

FOLDER = "apps/workspace/src"
COMMENTS = re.compile(r"/\*.*?\*/|(?m:(?<!:)//.*$)", re.DOTALL)
IMPORTS = re.compile(r"(?m)^\s*(?:import|export)\b[^;]*?\bfrom\s+\"[^\"]+\";|^import \"[^\"]+\";")
# Attributes that nobody reads or hears.
SILENT = re.compile(
    r"\b(?:className|href|id|htmlFor|type|name|autoComplete|aria-labelledby|aria-describedby|key|src|d)="
    r"(?:\"[^\"]*\"|\{`[^`]*`\})"
)
DRAWING = re.compile(r"[Mm]\s?\d")  # the lines of an icon
BETWEEN = re.compile(r">([^<>{}]*[A-Za-z][^<>{}]*)(?=[<{])|\}([^<>{}=;()]*[A-Za-z][^<>{}=;()]*)(?=<)")
QUOTED = re.compile(r"\"((?:[^\"\\\n]|\\.)*)\"|`([^`]*)`")


def words(text: str) -> set[str]:
    text = SILENT.sub("", IMPORTS.sub("", COMMENTS.sub("", text)))
    found = [a or b for a, b in BETWEEN.findall(text)]
    # A quoted text is for people if it has a space or begins with a capital letter.
    found += [q for pair in QUOTED.findall(text) if (q := pair[0] or pair[1]) and re.search(r"^[A-Z]|\w \w", q)]
    return {" ".join(one.split()) for one in found if re.search(r"[A-Za-z]{2}", one) and not DRAWING.match(one)}


def git(*arguments: str) -> str:
    done = subprocess.run(["git", *arguments], capture_output=True, check=True)
    return done.stdout.decode("utf-8")


def of_commit(commit: str) -> set[str]:
    names = git("ls-tree", "-r", "--name-only", commit, "--", FOLDER).splitlines()
    texts = (git("show", f"{commit}:{name}") for name in names if name.endswith((".tsx", ".ts")))
    return set().union(*map(words, texts))


def of_now() -> set[str]:
    names = git("ls-files", "--cached", "--others", "--exclude-standard", "--", FOLDER).splitlines()
    found: set[str] = set()
    for name in names:
        if name.endswith((".tsx", ".ts")):
            try:
                with open(name, encoding="utf-8") as file:
                    found |= words(file.read())
            except FileNotFoundError:
                pass  # removed, but not committed yet
    return found


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = of_now()
    if len(sys.argv) == 1:
        print("\n".join(sorted(now)))
    else:
        before = of_commit(sys.argv[1])
        for sign, texts in (("-", before - now), ("+", now - before)):
            for text in sorted(texts):
                print(sign, text)
        print(f"{len(before)} texts before, {len(now)} now")
