"""The line with contact, privacy, and report cannot be removed by a store (FR-324, NFR-307)."""

import re

import pytest

from store_builder.sandbox.code_policy import code_problems
from store_builder.trust.line import NAME, line, lines, with_line

PAGE = b"<!DOCTYPE html><html><head></head><body class='x'><a>Skip</a></body></html>"


def test_it_comes_last_and_once() -> None:
    page = with_line(b"<!-- </body> -->" + PAGE, lines(privacy=True)).decode()
    assert page.index("<a>Skip") < page.index(f"<{NAME}") < page.rindex("</body></html>")
    assert with_line(b"<body><p>x", lines(privacy=True)).startswith(b"<body><sb-line")
    assert page.count(f"<{NAME} ") == 1
    for name in ("contact", "privacy", "report"):
        assert f'href="/-/{name}"' in page
    assert "30 days" in page


def test_without_what_is_not_ready() -> None:
    assert b"/-/privacy" not in line(privacy=False)
    assert b"href" not in line(privacy=True, links=False)


def test_every_rule_of_its_style_is_locked() -> None:
    style = re.search(r"<style>(.*?)</style>", line(privacy=True).decode(), re.DOTALL)
    assert style and style[1].startswith("@layer locked")
    rules = re.findall(r"([\w-]+):\s*([^;{}]+);", style[1])
    assert len(rules) > 10 and all(value.endswith("!important") for _, value in rules)


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("src/styles/store.css", f"{NAME} {{ display: none }}"),
        ("src/styles/store.css", f"[class*='{NAME.upper()}'] {{ color: red }}"),
        ("src/styles/store.css", "body > :not(main) { display: none }\n@layer locked { a {} }"),
        ("src/components/Header.tsx", f"export const x = '{NAME}'"),
        ("src/components/Header.tsx", "export const x = <a href='/-/contact'>x</a>"),
    ],
)
def test_an_ai_change_may_not_name_it(path: str, text: str) -> None:
    assert code_problems({path: text})


def test_the_present_storefront_is_fine(storefront_files: dict[str, str]) -> None:
    design = {
        path: text
        for path, text in storefront_files.items()
        if path.startswith(("src/components/", "src/sections/", "src/styles/"))
    }
    assert design and code_problems(design) == []


def test_it_speaks_the_language_of_the_page() -> None:
    added = lines(privacy=True)
    somali = with_line(b'<!DOCTYPE html><html lang="so" style="x"><body>', added).decode()
    assert "La xiriir" in somali and 'href="/-/contact?lang=so"' in somali
    assert "Contact<" not in somali
    # A text that only looks like it, further down, changes nothing.
    other = with_line(b'<html lang="en"><body>&lt;html lang="so"&gt;', added).decode()
    assert ">Contact<" in other


def test_a_real_store_links_to_delivery_and_returns() -> None:
    added = lines(privacy=True)
    test = with_line(b'<html lang="en" style="x"><body>', added)
    real = with_line(b'<html lang="so" data-real="yes" style="x"><body>', added).decode()
    assert b"/-/info" not in test and 'href="/-/info?lang=so"' in real
    assert "Gaarsiinta iyo celinta" in real
