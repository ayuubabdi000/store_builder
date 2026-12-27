"""The pages below /-/ that belong to buying (contracts/shopper-pages.md).

They work without JavaScript and load nothing. A store's own design can neither see nor change them.
"""

import html
import re
from decimal import Decimal
from typing import Any
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Request, Response

from store_builder.commerce.selling import is_real, ways
from store_builder.core.config import Settings
from store_builder.core.database import HostedData, Language, Record, StoreData
from store_builder.previews.pages import protected
from store_builder.shopping.words import WORDS
from store_builder.trust.pages import POLICY, languages

# The same calm look in every store. See specs/005-customer-journey/preview.html.
STYLE = """body{margin:0;font:1rem/1.6 system-ui,sans-serif;color:#26302c;background:#f6f7f5}
a{color:#0b4f8a}.top{background:#fff;border-bottom:1px solid #d5dad7}
.top div{max-width:34rem;margin:auto;padding:.6rem 1rem;display:flex;flex-wrap:wrap;
justify-content:space-between;align-items:center;gap:0 1rem}
.top strong{font-size:1.125rem;overflow-wrap:anywhere}.top a{padding:.625rem 0}
main{max-width:34rem;margin:0 auto;padding:1.25rem 1rem 3rem}
h1{font-size:1.6rem;line-height:1.2;margin:.5rem 0}h2{font-size:1.125rem;margin:0 0 .5rem}
p{margin:.5rem 0;overflow-wrap:anywhere}.text{white-space:pre-line}.soft{color:#55605b}
.box{background:#fff;border:1px solid #d5dad7;border-radius:.75rem;
padding:1rem 1.1rem;margin:1rem 0}
.warn{border-color:#d9b25c;background:#fdf7e7}dl{margin:0}
dl div{display:flex;justify-content:space-between;gap:1rem;padding:.45rem 0;
border-top:1px solid #e4e8e5}dl div:first-child{border-top:0}
dt,dd{margin:0;min-width:0;overflow-wrap:anywhere}dd{flex:none;max-width:60%;text-align:right}
.go{box-sizing:border-box;display:block;margin-top:.75rem;padding:.8rem 1.25rem;font-weight:600;
color:#1f5c4a;background:#fff;border:1px solid #1f5c4a;border-radius:.5rem;text-align:center;
text-decoration:none}:focus-visible{outline:3px solid #0b4f8a;outline-offset:2px}"""

SIGNS = {"USD": "$", "EUR": "€", "GBP": "£"}


def money(minor: int, currency: str) -> str:
    """As the store's own pages write it: "$12.50", or "KES 1,200"."""
    amount = Decimal(minor) / 100
    text = f"{amount:,.0f}" if minor % 100 == 0 else f"{amount:,.2f}"
    return f"{SIGNS[currency]}{text}" if currency in SIGNS else f"{currency}\u00a0{text}"


def page(language: Language, store: str, title: str, body: str) -> str:
    words = WORDS[language]
    name = html.escape(store)
    return (
        f'<!doctype html><html lang="{language}"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><meta name="robots" content="noindex">'
        f"<title>{html.escape(title)} | {name}</title><style>{STYLE}</style>"
        f'<div class="top"><div><strong>{name}</strong><a href="/">{words["back"]}</a></div></div>'
        f"<main><h1>{html.escape(title)}</h1>{body}</main></html>"
    )


def _rows(rows: list[tuple[str, str]]) -> str:
    """Every text is made safe here, and nowhere else."""
    lines = (
        f"<div><dt>{html.escape(name)}</dt><dd>{html.escape(value)}</dd></div>"
        for name, value in rows
    )
    return f"<dl>{''.join(lines)}</dl>"


def info(selling: Record, currency: str, words: dict[str, Any], question: str) -> str:
    """Everything that a shopper should know before buying (FR-439)."""

    def price(minor: int) -> str:
        return money(minor, currency) if minor else words["free"]

    ways_to_get = [
        (f"{area['name']}, {area['time']}" if area["time"] else area["name"],
         price(area["price_minor"]))
        for area in selling["areas"]
    ]  # fmt: skip
    collect = selling["collect"]
    if collect["on"]:
        where = ", ".join(one for one in (collect["place"], collect["time"]) if one)
        ways_to_get.append((f"{words['collect']}: {where}", words["free"]))
    ways_to_pay = []
    for one in selling["methods"]:
        if one["on"]:
            most = one.get("highest_minor")
            limit = words["highest"].format(price=money(most, currency)) if most else ""
            ways_to_pay.append((one.get("service") or words["cash"], limit))
    days = selling["return_days"]
    back = words["days"].format(days=days) if days else words["no_days"]
    ask = f'<a class="go" href="{html.escape(question)}">{words["ask"]}</a>' if question else ""
    return (
        f'<section class="box"><h2>{words["delivery"]}</h2>{_rows(ways_to_get)}</section>'
        f'<section class="box"><h2>{words["pay"]}</h2>{_rows(ways_to_pay)}'
        f"<p>{words['directly']}</p></section>"
        f'<section class="box warn"><strong>{words["secret"]}</strong></section>'
        f'<section class="box"><h2>{words["returns"]}</h2><p>{back} {words["wrong"]}</p>'
        f'<p class="text">{html.escape(selling["returns"])}</p></section>'
        f'{ask}<a class="go" href="/-/contact">{words["contact"]}</a>'
    )


def shopping_routes(settings: Settings) -> APIRouter:
    """For the program that shows stores."""
    router = APIRouter(prefix="/-", tags=["shopping"])
    base = re.escape(urlsplit(settings.shops_origin).netloc)
    address = re.compile(rf"([a-z0-9-]{{1,63}})\.{base}")

    async def real_store(request: Request) -> tuple[StoreData, Record] | None:
        """The store at this address, if shoppers can really buy there."""
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        store = await hosted.open_shop(host[1]) if host else None
        if store is None or not is_real(about := await store.about()):
            return None
        return store, about

    def spoken(request: Request, about: Record) -> Language:
        wanted = request.query_params.get("lang") or about.get("language")
        return "so" if wanted == "so" and "so" in languages(settings) else "en"

    @router.get("/info")
    async def show(request: Request, product: str = "") -> Response:
        found = await real_store(request)
        if found is None:
            missing = page("en", "Store Builder", "There is nothing here", "")
            return protected(Response(missing, 404, media_type="text/html"), POLICY)
        store, about = found
        language = spoken(request, about)
        brand = await store.find_one("brand_profiles", {"status": "approved"}) or {}
        sold = await store.find_one("products", {"status": "approved"}) or {}
        question = f"/-/ask?product={quote(product[:140])}" if product else ""
        words = WORDS[language]
        body = info(await ways(store), sold.get("currency", "USD"), words, question)
        shown = page(language, brand.get("name", ""), words["info"], body)
        return protected(Response(shown, media_type="text/html"), POLICY)

    return router
