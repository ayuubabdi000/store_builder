"""The page of a receipt, which also prints well (006, FR-513). Every text is made safe here."""

import html
from datetime import datetime
from typing import Any

from store_builder.core.database import Language, Record
from store_builder.shopping.looks import TIMES, money, page

e = html.escape
MINUS = "\N{MINUS SIGN}"
# No button prints without a script, so the page says how. On paper, that line is gone.
STYLE = """<style>.paper{background:#fff;border:1px solid #d5dad7;border-radius:.75rem;
padding:1.25rem}.paper table{width:100%;border-collapse:collapse;margin:1rem 0}
.paper th,.paper td{padding:.4rem 0;text-align:left;vertical-align:top;border-top:1px solid #e4e8e5;
overflow-wrap:anywhere}
.paper td:last-child,.paper th:last-child{text-align:right;padding-left:.75rem;white-space:nowrap}
.paper tfoot tr:last-child th,.paper tfoot tr:last-child td{font-size:1.2rem;font-weight:700}
.paper tbody th{font-weight:400}@media print{body{background:#fff}.top,.no-print{display:none}
.paper{border:0;padding:0}main{max-width:none;padding:0}.paper+.paper{break-before:page}}</style>"""

WORDS: dict[Language, dict[str, str]] = {
    "en": {
        "paid": "Receipt {number}",
        "back": "Money back {number}",
        "of": "Belongs to receipt {number}. That one stays as it is.",
        "date": "Date",
        "order": "Order",
        "seller": "Seller",
        "tax_number": "Tax number",
        "buyer": "For",
        "product": "Product",
        "price": "Price",
        "discount": "Discount",
        "delivery": "Delivery",
        "total": "Total",
        "total_back": "Money that went back",
        "tax": "Of this, {rate}% tax",
        "tax_free": "Without tax",
        "tax_free_sum": "Of this, without tax",
        "missing": "Still missing",
        "paid_with": "Paid with",
        "cash": "Cash",
        "print": "To print it, or to save it as a file, choose “Print” or “Share” in the menu of "
        "your browser.",
        "back_to": "Back to the order",
        "by": "Written with Store Builder for the seller, who received the money directly.",
    },
    "so": {
        "paid": "Rasiidh {number}",
        "back": "Lacag celin {number}",
        "of": "Waxay ka tirsan tahay rasiidhka {number}. Kaasi sidiisii ayuu ahaanayaa.",
        "date": "Taariikhda",
        "order": "Dalabka",
        "seller": "Iibiyaha",
        "tax_number": "Lambarka canshuurta",
        "buyer": "Loogu talagalay",
        "product": "Alaabta",
        "price": "Qiimaha",
        "discount": "Qiimo dhimis",
        "delivery": "Gaarsiinta",
        "total": "Wadarta",
        "total_back": "Lacagta la celiyay",
        "tax": "Waxaa ku jira {rate}% canshuur",
        "tax_free": "Canshuur la'aan",
        "tax_free_sum": "Waxaa ku jira canshuur la'aan",
        "missing": "Weli waa dhiman",
        "paid_with": "Lagu bixiyay",
        "cash": "Lacag caddaan ah",
        "print": "Si aad u daabacdo ama fayl ahaan u kaydsato, ka dooro “Print” ama “Share” liiska "
        "barowsarkaaga.",
        "back_to": "Ku noqo dalabka",
        "by": "Waxaa lagu qoray Store Builder iyadoo loogu talagalay iibiyaha, kaas oo si toos ah "
        "u helay lacagta.",
    },
}


def percent(rate: int) -> str:
    """750 is "7.5"."""
    return f"{rate / 100:.2f}".rstrip("0").rstrip(".")


def day_of(at: datetime) -> str:
    """In universal time, so that the shopper, the owner, and the table have the same day."""
    return at.strftime("%Y-%m-%d")


def facts_of(receipt: Record, language: Language) -> list[tuple[str, str]]:
    """Who, when, and for what. Those without a value are left out."""
    words = WORDS[language]
    seller, company = receipt["seller"], receipt.get("company")
    facts = [
        (words["date"], day_of(receipt["at"])),
        (words["order"], str(receipt["order_number"])),
        (words["seller"], ", ".join(one for one in (seller["name"], seller["address"]) if one)),
        (words["tax_number"], seller["number"]),
    ]
    if company:
        facts.append((words["buyer"], company["name"]))
        facts.append((words["tax_number"], company["number"]))
    return [(name, value) for name, value in facts if value]


def sums_of(receipt: Record, language: Language) -> tuple[list[tuple[str, str]], tuple[str, str]]:
    """What comes below the products, and the total. The page and the email use the same ones."""
    words, currency = WORDS[language], receipt["currency"]
    back = receipt["kind"] == "back"
    found = []
    if code := receipt.get("code"):
        less = f"{MINUS}{money(receipt['discount_minor'], currency)}"
        found.append((f"{words['discount']} {code}", less))
    if not back:
        found.append((words["delivery"], money(receipt["delivery_minor"], currency)))
    for one in receipt["taxes"]:
        if one["rate"]:
            name = words["tax"].format(rate=percent(one["rate"]))
            found.append((name, money(one["tax_minor"], currency)))
        else:
            found.append((words["tax_free_sum"], money(one["amount_minor"], currency)))
    if missing := receipt.get("missing_minor"):
        found.append((words["missing"], money(missing, currency)))
    total = (words["total_back" if back else "total"], money(receipt["total_minor"], currency))
    return found, total


def paper(receipt: Record, language: Language, *, alone: bool = False) -> str:
    """One receipt, as it is shown, printed, and put into the owner's file."""
    words, currency = WORDS[language], receipt["currency"]
    back = receipt["kind"] == "back"

    def row(name: str, value: str) -> str:
        return f"<tr><th scope=row colspan=2>{e(name)}</th><td>{e(value)}</td></tr>"

    facts = facts_of(receipt, language)
    top = "".join(f"<div><dt>{e(n)}</dt><dd>{e(v)}</dd></div>" for n, v in facts)
    lines = ""
    for one in receipt["lines"]:
        name = f"{one['name']} ({one['label']})" if one["label"] else one["name"]
        free = f"<br><small>{words['tax_free']}</small>" if one["tax_free"] else ""
        lines += (
            f"<tr><th scope=row>{e(name)}{free}</th>"
            f"<td>{one['quantity']} {TIMES} {e(money(one['unit_minor'], currency))}</td>"
            f"<td>{e(money(one['total_minor'], currency))}</td></tr>"
        )
    others, last = sums_of(receipt, language)
    sums, total = "".join(row(*one) for one in others), row(*last)
    head = "" if back else (
        f"<thead><tr><th scope=col colspan=2>{words['product']}</th>"
        f"<th scope=col>{words['price']}</th></tr></thead>"
    )  # fmt: skip
    of = f"<p>{words['of'].format(number=receipt['of'])}</p>" if back else ""
    with_ = receipt["paid_with"] or words["cash"]
    title = e(words[receipt["kind"]].format(number=receipt["number"]))
    top = f"{'' if alone else f'<h2>{title}</h2>'}{of}<dl>{top}</dl>"
    return (
        f'<section class="paper" aria-label="{title}">{top}'
        f"<table>{head}<tbody>{lines}{sums}</tbody><tfoot>{total}</tfoot></table>"
        f'<p>{words["paid_with"]}: {e(with_)}</p><p class="soft">{words["by"]}</p></section>'
    )


def receipt_page(receipt: Record, store: str, language: Language, link: str) -> str:
    words: dict[str, Any] = WORDS[language]
    title = words[receipt["kind"]].format(number=receipt["number"])
    body = (
        f'{STYLE}<p class="no-print">{words["print"]}</p>{paper(receipt, language, alone=True)}'
        f'<a class="go no-print" href="{e(link)}">{words["back_to"]}</a>'
    )
    return page(language, store, title, body)
