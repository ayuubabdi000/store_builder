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
STYLE = f"""<style>@layer locked {{
{NAME}, {NAME} :not(style) {{ all: initial !important; }}
{NAME} {{ display: block !important; position: relative !important; z-index: 2147483647 !important;
  padding: 4px 16px !important; background: #fff !important; color: #26302c !important;
  border-bottom: 1px solid #d5dad7 !important; text-align: center !important;
  font: 14px/1.5 system-ui, sans-serif !important; }}
{NAME} span {{ color: #26302c !important; font: 14px/1.5 system-ui, sans-serif !important; }}
{NAME} a {{ display: inline-block !important; padding: 5px 8px !important;
  cursor: pointer !important;
  color: #0b4f8a !important; font: 14px/1.5 system-ui, sans-serif !important;
  text-decoration: underline !important; }}
{NAME} a:focus-visible {{ outline: 3px solid #0b4f8a !important; outline-offset: 1px !important; }}
{NAME}::before, {NAME}::after, {NAME} *::before, {NAME} *::after {{ content: none !important; }}
}}</style>"""
NOTE = "If you order, the owner of this store sees your name and email address for 30 days."


def line(*, privacy: bool, links: bool = True) -> bytes:
    pages = [("Contact", "contact"), *([("Privacy", "privacy")] if privacy else [])]
    pages.append(("Report this store", "report"))
    # In a preview they lead nowhere, because nobody else sees it.
    shown = "".join(
        f'<a href="/-/{page}">{name}</a>' if links else f"<span>{name} </span>"
        for name, page in pages
    )
    return f'<{NAME} role="note">{STYLE}{shown}<span> {NOTE}</span></{NAME}>'.encode()


def with_line(page: bytes, added: bytes) -> bytes:
    """Directly after the beginning of the page, and only once."""
    return BODY.sub(lambda found: found[0] + added, page, count=1)
