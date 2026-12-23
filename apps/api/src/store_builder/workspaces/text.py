"""Cleans text typed by people. It is stored as plain text and never treated as HTML."""

import unicodedata


def clean_text(value: str) -> str:
    """Removes control characters other than line breaks and tabs, and outer spaces."""
    value = value.replace("\r\n", "\n")
    return "".join(c for c in value if c in "\n\t" or unicodedata.category(c) != "Cc").strip()


def clean_line(value: str) -> str:
    return " ".join(clean_text(value).split())
