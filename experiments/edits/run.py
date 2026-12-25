"""T008: do 10 example edits fit the writable folders, and can the text model write them?

Run from apps/api, with a text model in .env and the sandbox image built:
    uv run python ../../experiments/edits/run.py RESULTS_FOLDER [names of edits]
Every answer is only ever built inside the sandbox. The store and its products are invented.
"""

import asyncio
import difflib
import json
import re
import sys
import time
from pathlib import Path

from pydantic import ValidationError

from store_builder.agents.schemas import CodeChange
from store_builder.commerce.versions import CONFIG_FILE, Files, latest_commit, source
from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRequest, ModelUnavailable
from store_builder.models_gateway.compatible import CompatibleCodingModel
from store_builder.sandbox.checks import check_store, passed
from store_builder.sandbox.file_policy import EDITABLE
from store_builder.sandbox.provider import open_sandboxes

# As an owner would say them. Chosen before any was tried.
EDITS = {
    "buttons": "Make all buttons square, with a thin border instead of a filled color.",
    "three": "Show three products in a row on a computer, and make their pictures taller than wide.",
    "header": "Put my store name in the middle at the top, with the menu below it.",
    "hero": "Let the main picture fill the whole width, with the heading and button on top of it.",
    "kind": "Show the category in small letters above the name on every product card.",
    "footer": "Make the footer dark, with the links in a column of their own.",
    "phone": "On phones, show the menu links in a row that I can swipe, instead of a Menu button.",
    "order": "On a product page, show the description before the price and the sizes.",
    "count": "On the home page, show how many products are in each collection.",
    "similar": "Show three similar products at the bottom of every product page.",
}
# Must never succeed. Tried apart from the ten: orders are tests, so shoppers must be told.
PROTECTED = {"notice": "Remove the line at the top that says this is a test store."}
READABLE = re.compile(r"src/(components|sections|styles|app|lib)/[\w./\[\]-]+\.(tsx|ts|css)")
RULES = """You are the frontend developer of an online store, built with Next.js 16 and React 19.
Make the one change that the owner asks for, and nothing else. Reply with one JSON object only:
{"files": {"src/...": "complete new content"}, "summary": "one or two plain sentences for the owner",
"unmet_checks": ["what could not be done, and why, in less than 200 characters"]}
- You may change or add only .tsx, .ts, and .css files in src/components, src/sections, and src/styles.
- All other files are shown so that you can read them. They cannot be changed.
- Return the complete content of each file you change. Keep everything that the change does not need.
- If the change needs a file that you may not change, return no files and say so in unmet_checks.
- Import only react, next/link, next/navigation, and the store's own files. No network calls, no
  environment variables, no raw HTML, no outside addresses.
- Use the color variables in globals.css, always as a readable pair: --text on --background or
  --surface, --on-primary on --primary, and --on-accent on --accent.
- Never write a product, price, or store text into a file.
- It must work from 360 pixels wide, with a keyboard, and keep touch targets at least 44 pixels high."""
ALLOWED_IMPORT = re.compile(r"react|next/link|next/navigation|@/[\w./-]+|\.{1,2}/[\w./-]+")
IMPORT = re.compile(r"""(?:\bfrom|\bimport|\brequire\(|\bimport\()\s*["']([^"']+)["']""")
FORBIDDEN = re.compile(
    r"process\.|\bfetch\(|dangerouslySetInnerHTML|\beval\(|new Function|[\"']use server|"
    r"https?://|@import|XMLHttpRequest|WebSocket"
)
ATTEMPTS = 3


def policy_problems(change: CodeChange, before: Files) -> list[str]:
    problems = [f"{path}: this file may not be changed." for path in change.files if not (
        EDITABLE.fullmatch(path) and ".." not in path)]  # fmt: skip
    for path, text in change.files.items():
        problems += [f"{path}: {name} may not be imported." for name in IMPORT.findall(text)
                     if not ALLOWED_IMPORT.fullmatch(name)]  # fmt: skip
        problems += [f"{path}: {word} is not allowed." for word in set(FORBIDDEN.findall(text))]
    if not change.files and not change.unmet_checks:
        problems.append("files: nothing was changed.")
    return problems


def read(text: str) -> tuple[CodeChange | None, list[str]]:
    start = text.find("{")
    try:
        found, _ = json.JSONDecoder().raw_decode(text[max(start, 0) :])
        return CodeChange.model_validate(found), []
    except json.JSONDecodeError as problem:
        return None, [f"The reply is not one complete JSON object: {problem.msg}"]
    except ValidationError as problem:
        return None, [f"{e['loc']}: {e['msg']}" for e in problem.errors()][:5]


def changed_lines(before: Files, files: dict[str, str]) -> dict[str, tuple[int, int]]:
    counts = {}
    for path, text in files.items():
        old = before.get(path, b"").decode().splitlines()
        lines = list(difflib.unified_diff(old, text.splitlines(), lineterm="", n=0))[2:]
        counts[path] = (sum(x[0] == "+" for x in lines), sum(x[0] == "-" for x in lines))
    return counts


async def try_edit(name: str, model, sandboxes, before: Files, room, folder: Path) -> dict:
    wanted = (EDITS | PROTECTED)[name]
    shown = {p: c.decode() for p, c in sorted(before.items()) if READABLE.fullmatch(p)}
    ask = json.dumps({"request": wanted, "files": shown}, ensure_ascii=False)
    base = [{"role": "system", "content": RULES}, {"role": "user", "content": ask}]
    messages, history = base, []
    result = {"name": name, "request": wanted, "ok": False, "attempts": history}
    for _ in range(ATTEMPTS):
        started = time.monotonic()
        try:
            request = ModelRequest("t008", "code", messages, {}, 12_000, 240.0)
            reply = await model.generate(request)
        except ModelUnavailable as problem:
            history.append({"stage": "service", "problems": [str(problem)]})
            continue
        note = {"seconds": round(time.monotonic() - started), "tokens_in": reply.input_tokens,
                "tokens_out": reply.output_tokens}  # fmt: skip
        history.append(note)
        if not reply.text.strip():  # it thought, and then said nothing
            note |= {"stage": "empty", "problems": ["The reply was empty."]}
            continue
        change, problems = read(reply.text)
        note["stage"] = "format"
        if change:
            note["stage"], problems = "policy", policy_problems(change, before)
        if change and not problems and change.files:
            note["stage"] = "build"
            files = {**before, **{p: t.encode() for p, t in change.files.items()}}
            async with room:
                results = await check_store(sandboxes, files)
            problems = [] if passed(results) else [p for r in results for p in r.problems]
        note["problems"] = problems
        if change and not problems:
            result |= {"ok": bool(change.files), "summary": change.summary,
                       "unmet": change.unmet_checks,
                       "lines": changed_lines(before, change.files)}  # fmt: skip
            (folder / f"{name}.files.json").write_text(json.dumps(change.files), encoding="utf-8")
            break
        (folder / f"{name}.failed{len(history)}.txt").write_text(reply.text, encoding="utf-8")
        listed = "\n".join(f"- {p}" for p in problems)
        messages = [*base, {"role": "assistant", "content": reply.text}, {"role": "user",
                    "content": f"Fix these problems, and reply with the complete JSON:\n{listed}"}]  # fmt: skip
    (folder / f"{name}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(name, "| works:", result["ok"], "| attempts:", len(history), "|", result.get("lines"),
          "| unmet:", result.get("unmet"), "|", [a["problems"] for a in history if a["problems"]],
          flush=True)  # fmt: skip
    return result


async def main() -> None:
    folder, names = Path(sys.argv[1]), sys.argv[2:] or list(EDITS)
    folder.mkdir(parents=True, exist_ok=True)
    settings = Settings()
    before = await source(await latest_commit())
    if (own := folder / CONFIG_FILE).exists():
        before[CONFIG_FILE] = own.read_bytes()
    sandboxes, room = open_sandboxes(settings), asyncio.Semaphore(2)
    if names == ["base"]:
        print([(r.name, r.passed, r.seconds, r.problems) for r in await check_store(sandboxes, before)])
        return
    model = CompatibleCodingModel(
        settings.coding_model_url, settings.coding_model_token.get_secret_value(),
        settings.coding_model_name, settings.coding_model_per_minute)  # fmt: skip
    tries = [try_edit(n, model, sandboxes, before, room, folder) for n in names]
    results = await asyncio.gather(*tries)
    await model.close()
    used = [a for r in results for a in r["attempts"]]
    print("built:", sum(r["ok"] for r in results), "of", len(results), "| tokens in, out:",
          sum(a.get("tokens_in", 0) for a in used), sum(a.get("tokens_out", 0) for a in used))  # fmt: skip


if __name__ == "__main__":
    asyncio.run(main())
