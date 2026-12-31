"""How emails look, and that words of others stay words (013, story 6, FR-1229 to FR-1233)."""

import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr

from store_builder.agents.brand import contrast
from store_builder.core.config import Settings
from store_builder.mail.frames import Brand, Leads, Lists, Quotes, Says, look, on, plain
from store_builder.mail.orders import order_letter
from store_builder.mail.texts import KINDS, write
from store_builder.shopping.looks import TIMES

HOME, NOW = "https://store.example", datetime.now(UTC)
BAD = '<img src=x onerror=alert(1)> {{ admin }} {{{x}}} https://evil.example/a "quote" evil.shop'


class Seen(HTMLParser):
    """What an email program finds."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.asks: list[str] = []  # everything that is loaded or opened
        self.words, self._hidden = "", 0
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        self._hidden += tag in ("style", "title")
        self.asks += [v or "" for k, v in attrs if k in ("src", "href", "background", "action")]
        assert not [k for k, _ in attrs if k.startswith("on")], attrs

    def handle_endtag(self, tag: str) -> None:
        self._hidden -= tag in ("style", "title")
        self.words += " " if tag in ("p", "td", "a") else ""

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.words += data


def words(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u200c", "")).strip()


def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        mongodb_uri=SecretStr("mongodb://x"),
        shops_origin="https://shops.example",
    )


def order(**more: Any) -> dict[str, Any]:
    base = {
        "_id": uuid4(),
        "store_id": uuid4(),
        "number": 12,
        "language": "en",
        "currency": "USD",
        "total_minor": 4500,
        "customer_email": "amina@example.com",
        "step": "on_the_way",
        "steps": [{"step": "on_the_way", "at": NOW, "note": ""}],
        "payment": {"kind": "mobile", "service": "EVC Plus", "confirmed_at": NOW},
        "delivery": {"kind": "area", "name": "Hodan", "time": "today"},
    }
    return {**base, **more}


def found(**more: Any) -> dict[str, Any]:
    about = {"name": "Hodan Fashion", "public_name": "hodan", "contact": "asha@example.com"}
    colors = {"primary": "#7a1f4b", "background": "#ffffff"}
    base = {"order": order(), "colors": colors, "logo_tone": None, "receipts": []}
    return {**about, **base, **more}


@pytest.mark.parametrize("language", ["en", "so"])
@pytest.mark.parametrize("kind", KINDS)
def test_every_message_has_both(kind: str, language: str) -> None:
    letter = write(kind, language, "a@example.com", f"{HOME}/link#KEY", HOME, name=BAD, number="7")  # type: ignore[arg-type]
    seen = Seen(letter.html)
    assert f'lang="{language}"' in letter.html
    assert all(one.startswith(f"{HOME}/") for one in seen.asks), seen.asks
    assert not {"img", "script", "form", "link", "iframe"} & set(seen.tags)
    # The same words. Only an address alone in its line is a button there.
    said = words(letter.text.replace(f"\n\n{HOME}/link#KEY\n\n", "\n\n")).removesuffix(
        "Store Builder"
    )
    shown = words(seen.words).replace("Open the link", "").replace("Fur linkiga ", "")
    assert words(said) in words(shown.replace(" ,", ","))


def test_the_look_of_a_store() -> None:
    letter = order_letter(settings(), found(), "on_the_way")
    assert letter.sender == "Hodan Fashion through Store Builder"
    assert letter.answers_to == "asha@example.com"
    seen = Seen(letter.html)
    assert "#7a1f4b" in letter.html and "Hodan Fashion" in seen.words and "img" not in seen.tags
    [address] = seen.asks
    assert address.startswith("https://hodan.shops.example/-/order/") and address in letter.text
    assert "Look at your order" in seen.words and "Never send anybody your PIN" in seen.words


@pytest.mark.parametrize(("tone", "behind"), [("light", "#1f2933"), ("dark", "#ffffff")])
def test_a_logo_can_always_be_seen(tone: str, behind: str) -> None:
    letter = order_letter(settings(), found(logo_tone=tone), "on_the_way")
    assert "https://hodan.shops.example/-/logo.png" in Seen(letter.html).asks
    assert 'alt="Hodan Fashion"' in letter.html  # what stands there without pictures
    assert f"background:{behind};border-radius:12px" in letter.html


@pytest.mark.parametrize("color", ["#ffff00", "#ffffff", "#000000", "#777777", "#36c0f0"])
def test_words_on_each_color_can_be_read(color: str) -> None:
    assert contrast(color, on(color)) >= 4.5


def test_words_of_others_stay_words() -> None:
    steps = [{"step": "on_the_way", "at": NOW, "note": BAD}]
    given = found(name=BAD, order=order(steps=steps))
    letter = order_letter(settings(), given, "on_the_way")
    seen = Seen(letter.html)
    assert "img" not in seen.tags and len(seen.asks) == 1
    assert words(BAD) in words(seen.words) and BAD in letter.text  # exactly as it was written
    # Programs make links by themselves. An invisible sign stops that.
    assert "evil.shop" not in letter.html and "https://evil" not in letter.html


def test_the_receipt_is_the_one_of_its_page() -> None:
    receipt = {
        "kind": "paid", "number": 3, "of": None, "at": NOW, "order_number": 12, "currency": "USD",
        "seller": {"name": "Asha Ali", "address": "Bakara", "number": "T1"},
        "lines": [{"name": "Long red dress", "label": "M", "quantity": 2, "unit_minor": 2000,
                   "total_minor": 4000, "tax_free": False}],
        "delivery_minor": 500, "taxes": [{"rate": 500, "amount_minor": 4500, "tax_minor": 214}],
        "total_minor": 4500, "paid_with": "EVC Plus",
    }  # fmt: skip
    paid = order(step="to_deliver", steps=[{"step": "to_deliver", "at": NOW, "note": ""}])
    letter = order_letter(settings(), found(order=paid, receipts=[receipt]), "to_deliver")
    for text in (letter.text, words(Seen(letter.html).words)):
        for one in ("Receipt 3", "Asha Ali, Bakara", "T1", f"2 {TIMES} Long red dress (M)", "$40",
                    "Delivery", "$5", "5% tax", "$2.14", "Total", "$45"):  # fmt: skip
            assert one in text, one
    # Only in the email about the step in which the money was confirmed.
    old = {**receipt, "at": NOW - timedelta(minutes=5)}
    later = order_letter(settings(), found(order=paid, receipts=[old]), "to_deliver")
    assert "Receipt 3" not in later.text


def test_both_versions_come_from_the_same_parts() -> None:
    parts = [Says("One\nTwo"), Quotes("Three"), Leads("Look: {address}", f"{HOME}/x"),
             Lists("Four", [("Five", "6")], ("Seven", "8"))]  # fmt: skip
    text = plain(parts)
    assert text == f"One\nTwo\n\n“Three”\n\nLook: {HOME}/x\n\nFour\nFive: 6\nSeven: 8\n"
    shown = words(Seen(look(parts, Brand("X"), "en", "T", "End")).words)
    for one in ("One", "Two", "“Three”", "Look", "Four", "Five 6", "Seven 8", "End"):
        assert one in shown, one
