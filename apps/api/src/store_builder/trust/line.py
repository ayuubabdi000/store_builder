"""Adds a line with contact, privacy, and report to every page of a store (FR-324).

The program that shows stores adds it, outside of the store's own code. So it is in stores that are
online already, and no design can leave it out. Its style is locked like the test notice: important
rules in a layer win over all rules outside of one, and a store's own styles may not use layers.
"""

import re

# A tag of our own, and not a <div>: the store's program (React) skips tags that it does not
# expect, but takes over one that it does, and then removes the line. See research.md of 004.
# A store's own code may not contain the name (sandbox/code_policy.py).
NAME = "sb-line"
BODY = re.compile(rb"<body\b[^>]*>", re.IGNORECASE)
END = b"</body>"
STYLE = f"""<style>@layer locked {{
{NAME}, {NAME} :not(style) {{ all: initial !important; }}
{NAME} {{ display: block !important; position: relative !important; z-index: 2147483647 !important;
  padding: 4px 16px !important; background: #fff !important; color: #26302c !important;
  border-top: 1px solid #d5dad7 !important; text-align: center !important;
  font: 14px/1.5 system-ui, sans-serif !important; }}
{NAME} span {{ color: #26302c !important; font: 14px/1.5 system-ui, sans-serif !important; }}
{NAME} a {{ display: inline-block !important; padding: 12px 8px !important;
  cursor: pointer !important;
  color: #0b4f8a !important; font: 14px/1.5 system-ui, sans-serif !important;
  text-decoration: underline !important; }}
{NAME} a:focus-visible {{ outline: 3px solid #0b4f8a !important; outline-offset: 1px !important; }}
html, body {{ height: auto !important; max-height: none !important;
  overflow-y: visible !important; }}
{NAME}::before, {NAME}::after, {NAME} *::before, {NAME} *::after {{ content: none !important; }}
}}</style>"""
# The Somali words must be approved by a Somali speaker, like all others.
WORDS = {
    "en": (
        "Contact",
        "Privacy",
        "Report this store",
        "If you order, the owner of this store sees your name and email address for 30 days.",
        "Delivery and returns",
        "If you order, the owner of this store sees your name, phone number, and address. They are "
        "deleted 30 days after your order has ended.",
        "My orders",
    ),
    "so": (
        "La xiriir",
        "Asturnaanta",
        "Ka warbixi dukaankan",
        "Haddii aad dalbato, milkiilaha dukaankan wuxuu arkaa magacaaga iyo iimaylkaaga 30 "
        "maalmood.",
        "Gaarsiinta iyo celinta",
        "Haddii aad dalbato, milkiilaha dukaankan wuxuu arkaa magacaaga, telefoonkaaga, iyo "
        "cinwaankaaga. Waxaa la tirtiraa 30 maalmood kaddib marka dalabkaagu dhammaado.",
        "Dalabyadayda",
    ),
}
SOMALI = re.compile(rb"<html\b[^>]*\slang=[\"']so[\"']")
# Set by a protected file of the store, only in a version that is made for real orders.
REAL = re.compile(rb"<html\b[^>]*\sdata-real=[\"']yes[\"']")


Lines = dict[tuple[str, bool], bytes]  # by the language, and whether the store is real


def lines(*, privacy: bool, links: bool = True) -> Lines:
    """The line for each kind of store."""
    return {
        (one, real): line(privacy=privacy, links=links, language=one, real=real)
        for one in WORDS
        for real in (False, True)
    }


def line(*, privacy: bool, links: bool = True, language: str = "en", real: bool = False) -> bytes:
    contact, private, report, test_note, info, real_note, mine = WORDS[language]
    note = real_note if real else test_note
    asked = "?lang=so" if language == "so" else ""
    pages = [
        (contact, "contact"),
        *([(info, "info"), (mine, "orders")] if real else []),
        *([(private, "privacy")] if privacy else []),
        (report, "report"),
    ]
    # In a preview they lead nowhere, because nobody else sees it.
    shown = "".join(
        f'<a href="/-/{page}{asked}">{name}</a>' if links else f"<span>{name} </span>"
        for name, page in pages
    )
    return f'<{NAME} role="note">{STYLE}{shown}<span> {note}</span></{NAME}>'.encode()


def with_line(page: bytes, added: Lines) -> bytes:
    """At the end of the page, only once, and in the page's own language.

    The store's own name comes first (design review of 2026-12-30). Its style also keeps the page
    long enough to scroll to it. A page without an end gets it at the beginning.
    """
    start = page[:2000]
    mine = added["so" if SOMALI.search(start) else "en", bool(REAL.search(start))]
    rest, end, after = page.rpartition(END)
    if end:
        return rest + mine + end + after
    return BODY.sub(lambda found: found[0] + mine, page, count=1)
