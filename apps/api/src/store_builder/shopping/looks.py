"""The look of the shopper's pages. It is the same in every store."""

import html
from decimal import Decimal

from store_builder.core.database import Language
from store_builder.shopping.words import WORDS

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
text-decoration:none}label,legend{display:block;font-weight:600;margin-top:1rem;padding:0}
label small,legend small,.pick small{font-weight:400;color:#55605b;font-size:.9375rem}
input:not([type=radio],[type=checkbox]),textarea,select{box-sizing:border-box;width:100%;min-height:3rem;
padding:.6rem .75rem;font:inherit;color:inherit;background:#fff;border:1px solid #6b7671;
border-radius:.5rem}textarea{min-height:6rem}label+input,label+textarea,label+select{margin-top:.35rem}
[aria-invalid=true]{border:2px solid #8f1d14!important}
fieldset{border:0;margin:1.25rem 0 0;padding:0;min-width:0}legend{margin:0}
.pick{display:flex;gap:.75rem;align-items:center;min-height:3rem;margin:.5rem 0 0;
padding:.5rem .9rem;background:#fff;border:1px solid #6b7671;border-radius:.5rem;font-weight:400;
box-sizing:border-box}.pick span{min-width:0;overflow-wrap:anywhere}
.pick:has(:checked){outline:2px solid #1f5c4a;outline-offset:-2px}.pick b{margin-left:auto}
.pick input{flex:none;width:1.25rem;height:1.25rem;margin:0;accent-color:#1f5c4a}
form:has(#collect:checked) .place{display:none}
button{box-sizing:border-box;display:block;width:100%;margin-top:1.25rem;min-height:3.25rem;
padding:.6rem 1.25rem;font:inherit;font-weight:600;color:#fff;background:#1f5c4a;border:0;
border-radius:.5rem}.plain{background:none;color:#0b4f8a;text-decoration:underline;
font-weight:400;margin-top:.25rem}
.second{color:#1f5c4a;background:#fff;border:1px solid #1f5c4a;margin-top:.75rem}
.hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.problem{color:#8f1d14;font-weight:600}
.sum{font-size:1.25rem;font-weight:700}.sum dd{max-width:70%}
.big dd{font-size:1.35rem;font-weight:700;overflow-wrap:anywhere;flex:0 1 auto}
.to dd{flex:0 1 auto;white-space:pre-line;overflow-wrap:anywhere}
.steps{list-style:none;margin:0;padding:0}
.steps li{position:relative;padding:0 0 1rem 2rem;overflow-wrap:anywhere}
.steps li::before{content:"";position:absolute;left:.3rem;top:.42rem;width:.8rem;height:.8rem;
border:2px solid #1f5c4a;border-radius:50%;background:#1f5c4a;box-sizing:border-box}
.steps li:not(:last-child)::after{content:"";position:absolute;left:.64rem;top:1.3rem;
bottom:-.3rem;width:2px;background:#d5dad7}.steps li:last-child{font-weight:700;padding-bottom:0}
.steps li:last-child::before{background:#fff;border-width:4px}
.steps small{display:block;font-weight:400;color:#55605b}
summary{padding:.8rem 0;color:#0b4f8a;text-decoration:underline;cursor:pointer}
details[open]{margin:.5rem 0 1rem}:focus-visible{outline:3px solid #0b4f8a;outline-offset:2px}"""

TIMES = "\u00d7"  # between a quantity and a product
SIGNS = {"USD": "$", "EUR": "€", "GBP": "£"}


def money(minor: int, currency: str) -> str:
    """As the store's own pages write it: "$12.50", or "KES 1,200"."""
    amount = Decimal(minor) / 100
    text = f"{amount:,.0f}" if minor % 100 == 0 else f"{amount:,.2f}"
    return f"{SIGNS[currency]}{text}" if currency in SIGNS else f"{currency}\u00a0{text}"


def page(language: Language, store: str, title: str, body: str, *, over: str = "") -> str:
    """`over` is a small line above the title."""
    words = WORDS[language]
    name = html.escape(store)
    above = f'<p class="soft">{html.escape(over)}</p>' if over else ""
    return (
        f'<!doctype html><html lang="{language}"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><meta name="robots" content="noindex">'
        f"<title>{html.escape(title)} | {name}</title><style>{STYLE}</style>"
        f'<div class="top"><div><strong>{name}</strong><a href="/">{words["back"]}</a></div></div>'
        f"<main>{above}<h1>{html.escape(title)}</h1>{body}</main></html>"
    )


def rows(lines_of: list[tuple[str, str]], last: str = "") -> str:
    """Every text is made safe here, and nowhere else."""
    lines = [
        f"<div><dt>{html.escape(name)}</dt><dd>{html.escape(value)}</dd></div>"
        for name, value in lines_of
    ]
    if last:
        lines[-1] = lines[-1].replace("<div>", f'<div class="{last}">', 1)
    return f"<dl>{''.join(lines)}</dl>"
