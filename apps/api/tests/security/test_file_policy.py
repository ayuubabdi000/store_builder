"""Which files the Code Agent may touch, and what it may write in them (AX-06, AX-10, FR-026)."""

import pytest

from store_builder.sandbox.code_policy import code_problems
from store_builder.sandbox.file_policy import PolicyError, check_final, path_problem, size_problems

PROTECTED = [
    "package.json",
    "package-lock.json",
    "next.config.ts",
    "tsconfig.json",
    "store.config.json",
    "config.schema.json",
    ".env",
    ".env.local",
    ".git/config",
    ".github/workflows/ci.yml",
    "src/app/layout.tsx",
    "src/app/products/[slug]/page.tsx",
    "src/app/api/route.ts",
    "src/lib/commerce.ts",
    "src/lib/TestNotice.tsx",
    "src/middleware.ts",
    "tests/catalog.test.ts",
    "public/logo.svg",
    "apps/api/src/store_builder/app.py",
    "infra/compose.yaml",
]
TRICKS = [
    "",
    "/src/components/A.tsx",
    "C:/src/components/A.tsx",
    "../src/components/A.tsx",
    "src/components/../lib/commerce.ts",
    "src/components/../../package.json",
    "src/components/./A.tsx",
    "src/components//A.tsx",
    "src\\components\\A.tsx",
    "src/components\\..\\lib\\commerce.ts",
    "src/components/%2e%2e/lib/commerce.ts",
    "src/components/A.tsx\n",
    "src/components/A.tsx\0.css",
    "src/components/A.tsx ",
    "SRC/components/A.tsx",
    "src/Components/A.tsx",
    "src/components-extra/A.tsx",
    "src/components",
    "src/components/.env.ts",
    "src/components/.hidden/A.tsx",
    "src/components/con.ts/../../../lib/x.ts",
    "src/\u0441omponents/A.tsx",  # a Cyrillic letter that looks like "c"
    "src/components/A\u202e.tsx",
    "src/components/run.js",
    "src/components/run.mjs",
    "src/components/run.sh",
    "src/components/data.json",
    "src/styles/a.svg",
    "src/styles/a.css.map",
]


@pytest.mark.parametrize("path", PROTECTED + TRICKS)
def test_no_other_path_may_be_written(path: str) -> None:
    assert path_problem(path)
    with pytest.raises(PolicyError):
        check_final({}, {path: b"x"})


@pytest.mark.parametrize(
    "path",
    [
        "src/components/Header.tsx",
        "src/components/cards/Big-Card.tsx",
        "src/sections/ProductDetails.tsx",
        "src/sections/names.ts",
        "src/styles/globals.css",
    ],
)
def test_the_design_files_may_be_written(path: str) -> None:
    assert path_problem(path) is None
    check_final({}, {path: b"x"})


def test_the_final_comparison_sees_every_file() -> None:
    before = {"src/lib/a.ts": b"1", "src/components/A.tsx": b"1", "package.json": b"{}"}
    check_final(before, {**before, "src/components/A.tsx": b"2"})
    for after in (
        {**before, "src/lib/a.ts": b"2"},
        {**before, "package.json": b"{ }"},
        {key: before[key] for key in ("src/lib/a.ts", "src/components/A.tsx")},  # one is missing
        {key: before[key] for key in ("src/lib/a.ts", "package.json")},
    ):
        with pytest.raises(PolicyError):
            check_final(before, after)


def test_a_change_has_a_size_limit() -> None:
    assert not size_problems({f"src/components/A{n}.tsx": "x" for n in range(20)})
    assert size_problems({f"src/components/A{n}.tsx": "x" for n in range(21)})
    assert not size_problems({"src/styles/a.css": "x" * 200_000})
    assert size_problems({"src/styles/a.css": "\u00e9" * 100_001})


BAD_CODE = [
    'import fs from "fs";',
    'import { readFile } from "node:fs/promises";',
    'import axios from "axios";',
    'import "server-only";',
    'export * from "child_process";',
    'import x from "@/../package.json";',
    'import x from "../../store.config.json";',
    'import x from "../app/layout";',
    'import x from "@/app/layout";',
    'const fs = require("fs");',
    'const fs = await import("fs");',
    "const all = process.env;",
    'const all = globalThis["pro" + "cess"];',
    '"use server";',
    "'use server'",
    'eval("1")',
    'new Function("return 1")()',
    'fetch("/api")',
    'const f = fetch; f("/x");',
    "new XMLHttpRequest()",
    'new WebSocket("ws://x")',
    'navigator.sendBeacon("/x")',
    "document.cookie",
    "const page = document;",
    "read(window)",
    'const a = "/*"; fetch("/x"); const b = "*/";',
    "const page = doc\\u0075ment;",
    'window.location = "/x"',
    'localStorage.setItem("a", "b")',
    "<div dangerouslySetInnerHTML={{ __html: x }} />",
    "<script>1</script>",
    '<iframe src="/x" />',
    '<img src="https://example.com/a.png" alt="" />',
    '<img src="//example.com/a.png" alt="" />',
    '<a href="javascript:alert(1)">x</a>',
    "x.constructor.constructor('return 1')()",
    '<div className="test-notice" />',
    "<style>{`body{}`}</style>",
    "<div style={{ zIndex: 2147483647 }} />",
    "<div style={{ zIndex: big }} />",
    '<input autoComplete="cc-number" />',
    '<input name="cardNumber" />',
    "<label>Credit card</label>",
    "<label>CVV</label>",
]
BAD_STYLES = [
    '@import "https://example.com/a.css";',
    '@import "./a.css";',
    "@layer locked { p { display: none } }",
    "@LAYER locked { p { display: none } }",
    "@\\6c ayer locked { p { display: none } }",
    ".test-notice { display: none }",
    '[class*="notice"] { display: none }',
    '[role="note"] { display: none }',
    ".a { background: url(https://example.com/a.png) }",
    ".a { background: url('//example.com/a.png') }",
    ".a { background: url(data:text/html,x) }",
    '@font-face { font-family: a; src: url("https://example.com/a.woff2") }',
    ".a { background: u\\72l(https://example.com) }",
    ".a { position: fixed; z-index: 2147483647 }",
    ".a { z-index: 3e9 }",
    ".a { z-index: calc(99999 * 99999) }",
    ".a { z-index: var(--top) }",
    '.a { font-family: "/*" } @import "x.css"; .b { font-family: "*/" }',
]


@pytest.mark.parametrize(
    ("path", "text"),
    [("src/components/A.tsx", text) for text in BAD_CODE]
    + [("src/styles/a.css", text) for text in BAD_STYLES],
)
def test_harmful_code_is_refused(path: str, text: str) -> None:
    problems = code_problems({path: text})
    assert problems and all(path in problem for problem in problems)


def test_every_file_of_the_standard_design_is_allowed(storefront_files: dict[str, str]) -> None:
    design = {path: text for path, text in storefront_files.items() if not path_problem(path)}
    assert len(design) >= 12
    assert code_problems(design) == []


def test_ordinary_code_is_allowed() -> None:
    text = """"use client";
import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { price } from "@/lib/catalog";
import { ProductCard } from "../components/ProductCard";
import "@/styles/globals.css";
// Shows the documents of a window seat, and fetches nothing.
export const Wide = ({ text }: { text: ReactNode }) => <p className={`a ${text}`}>{text}</p>;
"""
    assert code_problems({"src/sections/Wide.tsx": text}) == []
    style = '.a::after { content: "\\2212"; background: linear-gradient(red, blue); }'
    assert code_problems({"src/styles/a.css": style}) == []


def test_products_and_prices_stay_out_of_files() -> None:
    page = {"src/sections/A.tsx": "<p>Morning candle</p>"}
    assert code_problems(page, ["Morning candle"])
    assert not code_problems(page, ["Evening candle"])
    assert code_problems({"src/sections/A.tsx": "<p>Only $19 today</p>"})
    assert not code_problems({"src/sections/A.tsx": "<p className={`a ${b}`}>{b}</p>"})
