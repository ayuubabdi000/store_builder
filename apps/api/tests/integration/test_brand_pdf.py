"""The brand as a PDF has every part of it, and nothing of anybody else (009, FR-815)."""

import re
import zlib
from typing import Any

import pytest
from fastapi import FastAPI

from store_builder.commerce.brand_pdf import brand_pdf
from tests.fakes.coding_model import BRAND, look
from tests.integration.test_accounts import browser
from tests.integration.test_helpers import join
from tests.shop import Shop

ESCAPED = re.compile(r"\\([()\\])")


def words(pdf: bytes) -> str:
    """What is printed, in one line. It needs no program for reading PDFs."""
    texts = []
    for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.DOTALL):
        try:
            page = zlib.decompress(stream).decode("latin-1")
        except zlib.error:
            continue
        texts += re.findall(r"\(((?:\\.|[^\\()])*)\) Tj", page)
    return " ".join(" ".join(ESCAPED.sub(r"\1", text) for text in texts).split())


def pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


def download(shop: Shop) -> Any:
    return shop.client.post(f"{shop.path}/brand/pdf", json={})


def record(**changes: Any) -> dict[str, Any]:
    made: dict[str, Any] = {
        "name": BRAND["name"], "tagline": BRAND["tagline"], "description": BRAND["description"],
        "tone": BRAND["voice"], "colors": BRAND["look"]["colors"], "font": "Lora",
        "details": {"style_words": ["natural"], "reason": BRAND["reason"]},
    }  # fmt: skip
    return {**made, **changes}


def test_every_part_is_in_it(shop: Shop) -> None:
    shop.submit()
    brand = shop.make_brand()
    answer = download(shop)
    assert answer.status_code == 200 and answer.content.startswith(b"%PDF-")
    assert answer.headers["content-type"] == "application/pdf"
    assert answer.headers["content-disposition"] == 'attachment; filename="brand.pdf"'
    text = words(answer.content)
    voice = brand["voice"]
    for part in (
        brand["name"], brand["tagline"], brand["description"], brand["font"], voice["tone"],
        *voice["use"], *voice["avoid"], *brand["style_words"], brand["reason"],
        *(color.upper() for color in brand["colors"].values()),
    ):  # fmt: skip
        assert part in text, part
    assert pages(answer.content) == 1


def test_a_changed_brand(shop: Shop) -> None:
    shop.submit()
    brand = shop.make_brand()
    same = ("tagline", "description", "voice", "colors", "font", "revision")
    body = {**{name: brand[name] for name in same}, "name": "Another Hive"}
    assert shop.client.put(f"{shop.path}/brand", json=body).status_code == 200
    text = words(download(shop).content)
    assert "Another Hive" in text and brand["name"] not in text


def test_there_is_no_brand_yet(shop: Shop) -> None:
    assert download(shop).status_code == 404


def test_the_longest_brand_stays_on_two_pages() -> None:
    phrases = [f"{number} " + "word " * 39 for number in range(8)]
    long = record(
        name="N" * 80, tagline="tag " * 40, description="text " * 200,
        tone={"tone": "calm " * 40, "use": phrases, "avoid": phrases},
        details={"style_words": ["w" * 60] * 6, "reason": "why " * 125},
    )  # fmt: skip
    made = brand_pdf(long)
    assert pages(made) <= 2 and words(made).count("text") == 200


@pytest.mark.parametrize(
    "strange",
    [
        "(a) \\ b) Tj ET (c",
        "<script>alert(1)</script> **bold** [link](https://example.com)",
        "%PDF /OpenAction << /S /JavaScript >>",
        "line\r\nline",
    ],
)
def test_texts_are_only_printed(strange: str) -> None:
    made = brand_pdf(record(description=strange))
    assert " ".join(strange.split()) in words(made)
    # No link, no form, and nothing that begins by itself.
    outside = re.sub(rb"stream\r?\n.*?\r?\nendstream", b"", made, flags=re.DOTALL)
    for command in (b"/JavaScript", b"/URI", b"/Annots", b"/AA", b"/AcroForm"):
        assert command not in outside, command


def test_letters_that_cannot_be_printed() -> None:
    """It names the place where they can be read, and prints no boxes."""
    text = words(
        brand_pdf(
            record(
                tagline="شمع طبيعي", description="Dukaanka \u201cShumaca\u201d \u2013 waa kan\u2026"
            )
        )
    )
    assert "These letters cannot be printed here" in text
    assert 'Dukaanka "Shumaca" - waa kan...' in text


def test_dark_and_light_colors() -> None:
    for primary in ("#ffffff", "#000000"):
        assert brand_pdf(record(colors=look(primary=primary)["colors"])).startswith(b"%PDF-")


def test_only_the_owner_gets_it(app: FastAPI, shop: Shop) -> None:
    shop.submit()
    shop.make_brand()
    helper = join(app, shop, products=True)
    assert helper.post(f"{shop.path}/brand/pdf", json={}).status_code == 403
    assert browser(app, shop.client).post(f"{shop.path}/brand/pdf", json={}).status_code == 401
