"""What a store's own files may contain (FR-028, NFR-005).

These checks lower the risk, but cannot prove that code is safe. The sandbox, which has no network
and no secrets, is the main protection.
"""

import re
from collections.abc import Mapping, Sequence
from posixpath import normpath

IMPORT = re.compile(r"""(?:\bfrom|\bimport)\s*["']([^"'\n]*)["']""")
PACKAGES = ("react", "next/link", "next/navigation")
OWN = re.compile(r"src/(?:components|sections|styles|lib)/[\w/-]+(?:\.module)?(?:\.tsx?|\.css)?")

# The notice has the highest place there is, and what comes later wins a tie. So only small, plain
# numbers may be used.
TOP = r"z-?index\b(?![\"']?\s*:\s*[\"'{]?-?(?:\d{1,4}|auto)\b(?![.\w]))"

# What is refused in code, and the name that the Code Agent and the log see.
CODE = {
    "loading code while running": r"\brequire\b|\bimport\s*\(|\beval\b|\bFunction\s*\("
    r"|\.constructor\b",
    "settings of the server": r"\bprocess\b\s*[.\[?]|\bprocess\.env|=\s*process\b|\bglobalThis\b",
    "server actions": r"""["']use server["']""",
    "network calls": r"\bfetch\s*[(;,)]|\bXMLHttpRequest\b|\bWebSocket\b|\bEventSource\b"
    r"|\bsendBeacon\b",
    "the browser's own objects": r"\b(?:document|window)\s*[^\s\w]|=\s*(?:document|window|self)\b"
    r"|\b(?:self|top|parent)\s*[.\[]\s*[\w\"'`]"
    r"|\b(?:localStorage|sessionStorage|indexedDB)\b",
    "raw HTML": r"dangerouslySetInnerHTML|\b(?:inner|outer)HTML\b|insertAdjacentHTML"
    r"|<\s*(?:script|iframe|object|embed|style|link|base|meta)\b",
    "addresses outside the store": r"\b(?:https?|wss?|ftp):|[\"'`(]\s*//\w|\bjavascript:",
    "the test store notice": r"test-notice|TestNotice",
    "our own line and pages": r"(?i:sb-line)|[\"'`(]\s*/-/",
    "hidden letters": r"\\[ux]",
    "a place above the notice": f"(?i:{TOP})",
    "payment details": r"(?i:\bcc-(?:name|number|exp|csc)|\bcvv\b|\bcvc\b|\bcard[ _-]?number"
    r"|\bcredit[ _-]?card|\biban\b)",
    "a fixed price": r"[$\u20ac\u00a3]\s?\d",
}
STYLES = {
    "rules from other files": r"@import\b",
    "layers": r"@layer\b",
    "the test store notice": r"notice|role\s*[*^$~|]?=",
    "addresses": r"\burl\s*\(|\bimage-set\s*\(|\bsrc\s*\(|\b(?:https?|data|javascript):",
    "our own line": r"(?i:sb-line)",
    "hidden letters": r"\\",
    "a place above the notice": TOP,
}
CONTENT = re.compile(r"""\bcontent\s*:\s*(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')""")


def _import_problem(path: str, name: str) -> str | None:
    if name in PACKAGES:
        return None
    if name.startswith("@/"):
        target = "src/" + name[2:]
    elif name.startswith("."):
        target = normpath(f"{path.rpartition('/')[0]}/{name}")
    else:
        return f"{path}: {name[:60]!r} may not be imported. Use only {', '.join(PACKAGES)}."
    if ".." in target or not OWN.fullmatch(target):
        return f"{path}: {name[:60]!r} may not be imported. Use only the store's design files."
    return None


def code_problems(files: Mapping[str, str], products: Sequence[str] = ()) -> list[str]:
    """What must change before these files may be used. `products` are names that stay data."""
    problems = []
    for path, text in files.items():
        style = path.endswith(".css")
        # Comments are read too. What looks like one could be a text with code behind it.
        read = CONTENT.sub("", text) if style else text
        if not style:
            found = (_import_problem(path, name) for name in IMPORT.findall(text))
            problems += [problem for problem in found if problem]
        for what, pattern in (STYLES if style else CODE).items():
            if match := re.search(pattern, read, re.IGNORECASE if style else 0):
                used = match[0].strip()[:40]
                problems.append(f"{path}: {what} may not be used. Remove {used!r}.")
        named = [name for name in products if len(name) > 5 and name in read]
        problems += [f"{path}: read {name!r} from the product instead." for name in named[:3]]
    return problems
