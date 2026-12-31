"""How an email looks, and the same words as plain text (013, FR-1229 to FR-1233, R10).

Both are made from the same parts, so they always say the same. Email programs read no style
sheets, so every tag has its own style, and tables hold things in place. Nothing is loaded from
anywhere but the store: no script, no font, and no sign that says that somebody has read it.
"""

import html
import re
from collections.abc import Sequence
from dataclasses import dataclass

from store_builder.agents.brand import contrast
from store_builder.core.database import Language

INK, SOFT, LINE, PAGE, CARD = "#1f2933", "#52606d", "#d9dee3", "#f3f5f7", "#ffffff"
OURS = "#0f6b6b"  # of Store Builder
FONT = "font-family:system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
# Programs that can, show it dark. The others turn the colors around by themselves.
DARK = (
    "@media (prefers-color-scheme:dark){.page{background:#11161c!important}"
    ".card{background:#1b222a!important;border-color:#36414c!important}"
    ".card,.card p,.card h1,.card td,.card th{color:#eef2f6!important}"
    ".card a.in{color:#8fd3d3!important}.soft{color:#b3bfca!important}"
    ".line{border-color:#36414c!important}}"
)


@dataclass(frozen=True)
class Says:
    """A paragraph of ours."""

    text: str


@dataclass(frozen=True)
class Quotes:
    """What an owner or a shopper wrote. Only words, never a link."""

    text: str


@dataclass(frozen=True)
class Leads:
    """`text` has {address} where it stands in plain text. The look has a button in its place."""

    text: str
    address: str
    label: str = ""  # of the button, if the text has none


@dataclass(frozen=True)
class Points:
    """A paragraph of ours in which addresses below `home` are links."""

    text: str
    home: str


@dataclass(frozen=True)
class Lists:
    """Names with values, such as the lines of a receipt. The last one can be the sum."""

    title: str
    rows: Sequence[tuple[str, str]]
    total: tuple[str, str] | None = None


Part = Says | Quotes | Leads | Points | Lists


@dataclass(frozen=True)
class Brand:
    name: str
    color: str = OURS
    logo: str = ""  # its address
    logo_on: str = CARD  # behind the logo, so that a light one can be seen


def on(color: str) -> str:
    """White or black, whichever can be read better. One of both always can."""
    return max(("#ffffff", "#000000"), key=lambda one: contrast(color, one))


def quoted(text: str) -> str:
    """Words of others. A dot before a letter gets an invisible sign, because many programs make a
    link out of "shop.com" by themselves."""
    safe = html.escape(text)
    return re.sub(r"(?<=\w)\.(?=[^\W\d_])", ".&#8204;", safe).replace("://", ":&#8204;//")


def plain(parts: Sequence[Part]) -> str:
    found = []
    for one in parts:
        match one:
            case Says(text) | Points(text):
                found.append(text)
            case Quotes(text):
                found.append(f"“{text}”")
            case Leads(text, address, _):
                found.append(text.replace("{address}", address))
            case Lists(title, rows, total):
                lines = [f"{name}: {value}" for name, value in (*rows, *([total] if total else []))]
                found.append("\n".join([title, *lines] if title else lines))
    return "\n\n".join(found) + "\n"


def _row(name: str, value: str, strong: bool) -> str:
    weight, size = ("700", "18px") if strong else ("400", "16px")
    cell = f"padding:8px 0;border-top:1px solid {LINE};font-size:{size};font-weight:{weight}"
    return (
        f'<tr><td class="line" style="{cell};color:{INK};text-align:left;vertical-align:top">'
        f"{quoted(name)}</td>"
        f'<td class="line" style="{cell};color:{INK};text-align:right;vertical-align:top;'
        f'padding-left:12px">{quoted(value)}</td></tr>'
    )


def _ours(home: str) -> re.Pattern[str]:
    return re.compile(rf"{re.escape(home)}/[\w/#%?=&.~-]*[\w/#=-]")


def _linked(text: str, home: str, color: str) -> str:
    found, last = "", 0
    for address in _ours(home).finditer(text):
        found += quoted(text[last : address.start()])
        safe, last = html.escape(address[0]), address.end()
        found += f'<a class="in" href="{safe}" style="color:{color}">{safe}</a>'
    return (found + quoted(text[last:])).replace("\n", "<br>")


def _part(one: Part, brand: Brand) -> str:
    paragraph = f"margin:0 0 16px;font-size:16px;line-height:1.55;color:{INK}"
    match one:
        case Says(text):
            return f'<p style="{paragraph}">{quoted(text).replace(chr(10), "<br>")}</p>'
        case Quotes(text):
            shown = quoted(text).replace("\n", "<br>")
            beside = f"padding-left:12px;border-left:3px solid {LINE}"
            return f'<p style="{paragraph};{beside}">“{shown}”</p>'
        case Points(text, home):
            return f'<p style="{paragraph}">{_linked(text, home, brand.color)}</p>'
        case Leads(text, address, label):
            said = label or text.replace("{address}", "").strip().rstrip(":").strip()
            words = html.escape(said)
            return (
                '<table role="presentation" cellpadding="0" cellspacing="0" '
                'style="margin:0 0 16px">'
                f'<tr><td style="border-radius:8px;background:{brand.color}">'
                f'<a href="{html.escape(address)}" style="display:inline-block;padding:14px 22px;'
                f"font-size:16px;font-weight:600;line-height:1.3;color:{on(brand.color)};"
                f'text-decoration:none">{words}</a></td></tr></table>'
            )
        case Lists(title, rows, total):
            head = (
                f'<p style="{paragraph};margin-bottom:4px;font-weight:700">{quoted(title)}</p>'
                if title
                else ""
            )
            lines = "".join(_row(name, value, False) for name, value in rows)
            lines += _row(*total, True) if total else ""
            return (
                f'{head}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
                f'style="margin:0 0 16px;border-collapse:collapse">{lines}</table>'
            )


def look(parts: Sequence[Part], brand: Brand, language: Language, title: str, end: str = "") -> str:
    """`end` is a small line below the card, such as who sends it."""
    name = quoted(brand.name)
    if brand.logo:
        top = (
            f'<img src="{html.escape(brand.logo)}" alt="{html.escape(brand.name)}" height="48" '
            f'style="display:inline-block;height:48px;width:auto;max-width:240px;border:0;'
            f'font-size:20px;font-weight:700;color:{on(brand.logo_on)}">'
        )
        band = brand.logo_on
    else:
        band = brand.color
        top = f'<span style="font-size:20px;font-weight:700;color:{on(band)}">{name}</span>'
    body = "".join(_part(one, brand) for one in parts)
    small = (
        f'<p class="soft" style="margin:16px 8px 0;font-size:14px;line-height:1.5;color:{SOFT}">'
        f"{quoted(end)}</p>"
        if end
        else ""
    )
    return (
        f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        '<meta name="color-scheme" content="light dark">'
        f"<title>{quoted(title)}</title><style>{DARK}</style></head>"
        f'<body class="page" style="margin:0;padding:0;background:{PAGE}">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="page" '
        f'style="background:{PAGE}"><tr><td align="center" style="padding:24px 12px;{FONT}">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:560px;text-align:left"><tr>'
        f'<td style="padding:16px 24px;background:{band};border-radius:12px 12px 0 0;'
        f'border:1px solid {LINE};border-bottom:0">{top}</td></tr><tr>'
        f'<td class="card" style="padding:24px;background:{CARD};border:1px solid {LINE};'
        f'border-radius:0 0 12px 12px;color:{INK}">{body}</td></tr></table>{small}'
        "</td></tr></table></body></html>"
    )


OPEN: dict[Language, str] = {"en": "Open the link", "so": "Fur linkiga"}


def parts_of(text: str, home: str, language: Language) -> list[Part]:
    """The parts of a message that is written as one text. Only addresses of ours become links."""
    found: list[Part] = []
    for paragraph in text.strip().split("\n\n"):
        address = _ours(home).search(paragraph)
        if address is None:
            found.append(Says(paragraph))
        elif address[0] == paragraph.strip():
            found.append(Leads("{address}", address[0], OPEN[language]))
        else:
            found.append(Points(paragraph, home))
    return found
