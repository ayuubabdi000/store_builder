"""The pages for ordering, checking, paying, and following (contracts/shopper-pages.md).

Every text from an owner or a shopper is made safe with `e` or in `rows`.
"""

import html
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID

from store_builder.commerce.carts import CartView
from store_builder.commerce.order_steps import (
    ended_by_itself,
    is_paid,
    missing_money,
    money_to_return,
    sent_back,
)
from store_builder.core.database import Language, Record
from store_builder.shopping.details import COLLECT, FIELDS, Details
from store_builder.shopping.help import again_form, help_form, how_was_it, requests_box
from store_builder.shopping.looks import TIMES, money, page, rows
from store_builder.shopping.reviews import review_box
from store_builder.shopping.words import WORDS

e = html.escape
PAPERS = {"paid": "receipt", "back": "money_back"}
NO_TIMES = {"pay_hours": 0, "return_days": 0}  # not shown on the page with the full sum
OTHER: dict[Language, tuple[Language, str]] = {"en": ("so", "Soomaali"), "so": ("en", "English")}


def _problem(details: Details, name: str) -> tuple[str, str]:
    """The attributes of a field with a problem, and the words below it."""
    if name not in details.problems:
        return "", ""
    first = " autofocus" if next(iter(details.problems)) == name else ""
    text = f'<span class="problem" id="{name}-problem">{e(details.problems[name])}</span>'
    return f' aria-invalid="true" aria-describedby="{name}-problem"{first}', text


def _field(details: Details, name: str, label: str, small: str, attributes: str, most: int) -> str:
    wrong, text = _problem(details, name)
    value = e(details.given.get(name, ""))
    return (
        f'<label for="{name}">{label} <small>{small}</small></label>'
        f'<input id="{name}" name="{name}" value="{value}" maxlength="{most}" {attributes}{wrong}>'
        f"{text}"
    )


def _choices(
    details: Details, name: str, title: str, options: list[tuple[str, str, str, str]]
) -> str:
    """Each option is a value, its name, a smaller text, and a price."""
    wrong, text = _problem(details, name)
    chosen = details.given.get(name) or (options[0][0] if len(options) == 1 else "")
    shown = ""
    for number, (value, label, small, price) in enumerate(options):
        attributes = " checked" if value == chosen else ""
        if number == 0 or "autofocus" not in wrong:
            attributes += wrong
        mark = ' id="collect"' if value == COLLECT else ""
        more = f" <small>{e(small)}</small>" if small else ""
        price = f"<b>{e(price)}</b>" if price else ""
        shown += (
            f'<label class="pick"><input type="radio" name="{name}" value="{e(value)}" required'
            f"{mark}{attributes}><span>{e(label)}{more}</span>{price}</label>"
        )
        wrong = wrong.replace(" autofocus", "")
    return f"<fieldset><legend>{title}</legend>{shown}{text}</fieldset>"


def _in_other(language: Language, known: list[Language], do: str) -> str:
    """Another language keeps what was typed. It is the last button, so Enter never presses it."""
    other, name = OTHER[language]
    if other not in known:
        return ""
    return (
        f'<button class="plain" name="do" value="{do}" formaction="/-/order?lang={other}" '
        f'formnovalidate lang="{other}">{name}</button>'
    )


def _about(about: Record, words: dict[str, Any]) -> str:
    """Who sells, how to reach them, and what happens with returns (FR-429)."""
    seller = e((about.get("contact") or {}).get("name", "?"))
    links = "".join(
        f'<a href="{place}" target="_blank" rel="noopener">{words[name]}</a> {words["new_page"]}'
        f"{after}"
        for place, name, after in (
            ("/-/info", "returns", " · "),
            ("/-/contact", "contact", ""),
        )
    )
    return f'<p class="soft">{words["sold_by"].format(name=seller)} {links}</p>'


def _way(name: str, time: str) -> str:
    return f"{name}, {time}" if time else name


def details_form(
    details: Details,
    selling: Record,
    cart: CartView,
    language: Language,
    about: Record,
    known: list[Language],
    *,
    remembered: bool = False,
    news: bool = False,
) -> str:
    """`news`: whether this store has newsletters that a shopper can ask for."""
    words = WORDS[language]

    def price(minor: int) -> str:
        return money(minor, cart.currency) if minor else words["free"]

    ways = [
        (str(one["id"]), one["name"], one["time"], price(one["price_minor"]))
        for one in selling["areas"]
    ]
    collect = selling["collect"]
    if collect["on"]:
        where = f"{words['collect']}: {collect['place']}"
        ways.append((COLLECT, where, collect["time"], words["free"]))
    pays = []
    for one in selling["methods"]:
        if one["on"]:
            most = one.get("highest_minor")
            limit = words["highest"].format(price=money(most, cart.currency)) if most else ""
            pays.append((str(one["id"]), one.get("service") or words["cash"], limit, ""))
    company = details.given.get("company") or "company" in details.problems
    opened = " open" if company else ""
    alert = f'<p class="box" role="status">{words["kept"]}</p>' if remembered else ""
    if details.problems:
        alert = f'<p class="problem" role="alert">{words["fix"]}</p>'
    address_wrong, address_text = _problem(details, "address")
    so_far = (words["before_delivery"], money(cart.total_minor, cart.currency))
    bought = rows([*_bought(cart, words), so_far], "sum")
    return (
        f'{alert}<section class="box" aria-label="{words["products"]}">{bought}</section>'
        f'<p class="soft">{words["why"]}</p>'
        f'<form method="post" action="/-/order?lang={language}">'
        + _field(details, "name", words["name"], "", 'autocomplete="name" required', 80)
        + _field(
            details,
            "phone",
            words["phone"],
            f"{words['phone_help']}. {words['phone_why']}",
            'type="tel" autocomplete="tel" placeholder="+252" required',
            40,
        )
        + _choices(details, "way", words["how"], ways)
        + f'<div class="place"><label for="address">{words["address"]} '
        f"<small>{words['address_help'] if collect['on'] else ''}</small></label>"
        f'<textarea id="address" name="address" maxlength="300" autocomplete="street-address"'
        f"{address_wrong}>{e(details.given.get('address', ''))}</textarea>{address_text}</div>"
        + _choices(details, "pay", words["pay"], pays)
        + _field(
            details,
            "email",
            words["email"],
            words["email_help"],
            'type="email" autocomplete="email"',
            254,
        )
        + (_news_box(details, words) if news else "")
        + _field(
            details,
            "code",
            words["code"],
            words["code_help"],
            'autocomplete="off" autocapitalize="characters" spellcheck="false"',
            40,
        )
        + f"<details{opened}>"
        f"<summary>{words['company']}</summary>"
        + _field(
            details,
            "company",
            words["company_name"],
            words["company_help"],
            'autocomplete="organization"',
            120,
        )
        + _field(details, "tax_number", words["tax_number"], "", 'autocomplete="off"', 40)
        + "</details>"
        + '<label class="pick"><input type="checkbox" name="keep" value="yes"'
        + (" checked" if details.given.get("keep") else "")
        + f"><span>{words['keep_details']} <small>{words['keep_help']}</small></span></label>"
        + f'<button name="do" value="check">{words["to_check_page"]}</button>'
        + (
            '<button class="plain" name="do" value="forget-details" formnovalidate>'
            f"{words['forget_details']}</button>"
            if remembered
            else ""
        )
        + _in_other(language, known, "change")
        + f"</form>{_about(about, words)}"
    )


def _news_box(details: Details, words: dict[str, Any]) -> str:
    """Empty at the beginning. Without it, ordering is just as easy (013, FR-1235)."""
    ticked = " checked" if details.given.get("news") else ""
    return (
        f'<label class="pick"><input type="checkbox" name="news" value="yes"{ticked}>'
        f"<span>{words['news']} <small>{words['news_help']}</small></span></label>"
    )


def check_page(
    details: Details,
    cart: CartView,
    language: Language,
    about: Record,
    known: list[Language],
    *,
    changed: bool,
) -> str:
    """The full sum, before anything is ordered."""
    words, delivery, currency = WORDS[language], details.delivery, cart.currency
    total = money(details.total(cart), currency)
    lines = _bought(cart, words)
    cost = delivery["price_minor"]
    lines += [
        (_delivery_line(delivery, words), money(cost, currency) if cost else words["free"]),
        (words["total"], total),
    ]
    buyer = details.buyer(language, NO_TIMES)
    to = "\n".join(one for one in (buyer.name, buyer.phone, buyer.email, buyer.address) if one)
    hidden = "".join(
        f'<input type="hidden" name="{name}" value="{e(details.given[name])}">' for name in FIELDS
    )
    for name in ("keep", "news"):
        if details.given.get(name):
            hidden += f'<input type="hidden" name="{name}" value="yes">'
    alert = f'<p class="problem" role="alert">{words["changed"]}</p>' if changed else ""
    if cart.code_trouble:
        said = trouble_words(cart, words)
        alert += f'<p class="box warn" role="status">{e(said)}</p>'
    pay = details.payment.get("service") or words["cash"]
    return (
        f'{alert}<section class="box">{rows(lines, "sum")}</section>'
        f'<section class="box to">{rows([(words["to"], to), (words["paying"], pay)])}</section>'
        f"<p>{words['directly']}</p>{_about(about, words)}"
        f'<form method="post" action="/-/order?lang={language}">{hidden}'
        f'<input type="hidden" name="agreed" value="{details.agreed(cart)}">'
        f'<button name="do" value="order">{words["order_for"].format(price=e(total))}</button>'
        f'<button class="plain" name="do" value="change">{words["change"]}</button>'
        f"{_in_other(language, known, 'check')}</form>"
    )


def _bought(cart: CartView, words: dict[str, Any]) -> list[tuple[str, str]]:
    lines = [
        (
            f"{one.quantity} {TIMES} {one.name}{f' ({one.label})' if one.label else ''}",
            money(one.line_total_minor, cart.currency),
        )
        for one in cart.items
    ]
    if cart.code and not cart.code_trouble:
        lines.append(_discount(cart.code, cart.discount_minor, cart.currency, words))
    return lines


def _discount(code: str, minor: int, currency: str, words: dict[str, Any]) -> tuple[str, str]:
    return words["discount"].format(code=code), f"\N{MINUS SIGN}{money(minor, currency)}"


def trouble_words(cart: CartView, words: dict[str, Any]) -> str:
    """Why a code does not count."""
    missing = money(cart.code_missing_minor or 0, cart.currency)
    return str(words[cart.code_trouble or "code_unknown"]).format(price=missing)


def _delivery_line(delivery: Record, words: dict[str, Any]) -> str:
    where = _way(delivery["name"], delivery["time"])
    if delivery["kind"] == COLLECT:
        return f"{words['collect']}: {where}"
    return str(words["delivery_to"]).format(name=where)


def _ago(at: datetime, now: datetime, words: dict[str, Any]) -> str:
    """Without a time of day, because nobody knows the shopper's time zone here."""
    minutes = max(0, int((now - at).total_seconds() // 60))
    if minutes < 2:
        said = words["now"]
    elif minutes < 60:
        said = words["minutes"].format(n=minutes)
    elif minutes < 120:
        said = words["hour"]
    elif minutes < 48 * 60:
        said = words["hours"].format(n=minutes // 60)
    else:
        said = words["days_ago"].format(n=minutes // (24 * 60))
    return f'<time datetime="{at.isoformat()}">{said}</time>'


def times(
    records: Sequence[Record], field: str, now: datetime, words: dict[str, Any]
) -> dict[datetime, str]:
    return {one[field]: _ago(one[field], now, words) for one in records}


def _left(until: datetime, now: datetime, words: dict[str, Any]) -> str:
    hours = int((until - now).total_seconds() // 3600)
    if hours < 2:
        return str(words["for_hour"])
    if hours < 72:
        return str(words["for_hours"]).format(n=hours)
    return str(words["for_days"]).format(n=hours // 24)


def _initials(name: str) -> str:
    """Whoever finds the link learns no full name (FR-423)."""
    return " ".join(f"{part[0]}…" for part in name.split()[:3])


def _steps(order: Record, now: datetime, words: dict[str, Any]) -> str:
    shown = ""
    paid_before = False
    for number, one in enumerate(order["steps"]):
        step, before = one["step"], order["steps"][number - 1]["step"] if number else ""
        said = words[f"step_{step}"]
        if number == 0:
            said = words["ordered"]
        elif step == "to_deliver" and before in ("to_pay", "to_check", "canceled"):
            said, paid_before = words["step_paid"], True
        note = f"<small>{e(one['note'])}</small>" if one["note"] else ""
        shown += f"<li>{said}<small>{_ago(one['at'], now, words)}</small>{note}</li>"
    # Cash is paid with the delivery, so it has no step of its own.
    if is_paid(order) and not paid_before:
        at = _ago(order["payment"]["confirmed_at"], now, words)
        shown += f"<li>{words['step_paid']}<small>{at}</small></li>"
    return f'<ol class="steps">{shown}</ol>'


def next_words(order: Record, words: dict[str, Any], currency: str) -> tuple[str, str]:
    """The step in big words, and what to do next."""
    step, payment, delivery = order["step"], order["payment"], order["delivery"]
    total, cash = money(order["total_minor"], currency), payment["kind"] == "cash"
    if step == "canceled" and ended_by_itself(order) and not is_paid(order):
        return words["late_title"], words["late_next"]
    title = words[step].format(price=total, name=delivery["name"])
    text = words.get(f"{step}_next", "")
    if step == "to_pay" and payment.get("reference"):
        text = f"{words['not_found']} {text}"
    elif step == "canceled" and not is_paid(order):
        text = f"{text} {words['do_not_pay']}"
    elif step in ("to_deliver", "on_the_way", "ready"):
        text = words["to_deliver_next"] if is_paid(order) else ""
        if cash and not is_paid(order):
            text = words["cash_next"].format(price=total)
        if delivery["kind"] == COLLECT:
            text += " " + words["collect_at"].format(name=delivery["name"])
        if delivery["time"]:
            time = words["collect_time" if delivery["kind"] == COLLECT else "way_time"]
            text += " " + time.format(time=delivery["time"])
    return title, text


def _money_notes(order: Record, words: dict[str, Any], currency: str) -> str:
    notes = []
    payment = order["payment"]
    if order["step"] != "canceled" and (short := missing_money(order)):
        notes.append(words["missing"].format(price=money(short, currency)))
    if back := money_to_return(order):
        notes.append(words["extra"].format(price=money(back, currency)))
    elif "returned_at" in payment:
        sent = money(sent_back(order), currency)
        notes.append(words["sent_back"].format(price=sent, note=payment["returned_note"]))
    return "".join(f'<p class="box warn">{e(one)}</p>' for one in notes)


def _pay_box(
    order: Record,
    words: dict[str, Any],
    currency: str,
    language: Language,
    typed: str | None,
    *,
    closed: bool,
    changed: bool,
) -> str:
    """Everything that is needed to pay, in one place (FR-410 to FR-412).

    Of a closed store, nobody is told whom to pay. Who has paid before can still say so.
    """
    payment = order["payment"]
    details = rows(
        [
            (words["amount"], money(order["total_minor"], currency)),
            (payment["service"], payment["number"]),
            (words["receiver"], payment["name"]),
            (words["reason"], str(order["number"])),
        ]
    )
    mine, checking = payment.get("reference"), order["step"] == "to_check"
    alert = attributes = ""
    if typed is not None:
        alert = f'<p class="problem" id="wrong" role="alert">{words["bad_reference"]}</p>'
        attributes = ' aria-invalid="true" aria-describedby="wrong" autofocus'
    written = f"<p>{e(words['your_reference'].format(reference=mine))}</p>" if mine else ""
    title = words["correct"] if checking else words["paid_yet"]
    form = (
        f'<section class="box"><h2>{title}</h2>{written}{alert}'
        f'<form method="post" action="?lang={language}">'
        f'<label for="reference">{words["reference"]} <small>{words["reference_help"]}</small>'
        f'</label><input id="reference" name="reference" value="{e(typed or "")}" maxlength="60" '
        f'autocomplete="off" required{attributes}>'
        f'<button name="do" value="paid">{words["correct"] if checking else words["i_paid"]}'
        "</button></form></section>"
    )
    warning = (
        f'<section class="box warn"><strong>{words["secret"]}</strong> {words["nobody"]}</section>'
    )
    if closed:
        return warning + form
    ask = f'<p class="box warn"><strong>{words["changed_pay"]}</strong></p>' if changed else ""
    return f'{ask}<section class="box big">{details}</section>{warning}{form}'


def _contact(order: Record, about: Record, words: dict[str, Any], closed: bool) -> str:
    contact = about.get("contact") or {}
    if contact.get("phone") and contact.get("whatsapp"):
        text = quote(words["about_order"].format(number=order["number"]))
        chat = f"https://wa.me/{contact['phone'].removeprefix('+')}?text={text}"
        link = f'<a class="go" href="{chat}" rel="noreferrer">{words["write"]}</a>'
    else:
        link = ""
    if not closed:
        return f'{link}<a class="go" href="/-/contact">{words["contact"]}</a>'
    # The contact page of a closed store is closed too.
    if email := e(contact.get("email", "")):
        link += f'<a class="go" href="mailto:{email}">{email}</a>'
    if phone := contact.get("phone"):
        link += f'<a class="go" href="tel:{phone}">{phone}</a>'
    return link


def _save_link(address: str, words: dict[str, Any]) -> str:
    """Nothing is sent before the shopper presses send in WhatsApp themselves."""
    text = quote(f"{words['my_page']} {address}")
    return (
        f'<p class="soft">{words["save"]}</p>'
        f'<a class="go" href="https://wa.me/?text={text}" rel="noreferrer">{words["send_link"]}</a>'
        f'<label for="address">{words["copy"]}</label>'
        f'<input id="address" value="{e(address)}" readonly>'
    )


def _cancel(words: dict[str, Any], language: Language) -> str:
    return (
        f"<details><summary>{words['cancel']}</summary><p>{words['cancel_sure']}</p>"
        f'<form method="post" action="?lang={language}">'
        f'<button name="do" value="cancel">{words["cancel_yes"]}</button></form></details>'
    )


@dataclass
class Around:
    """What the page of an order needs to know besides the order."""

    store: str
    about: Record
    address: str  # of this page
    closed: bool = False
    pay_changed: bool = False  # the owner takes money in another way by now
    typed: str | None = None  # a payment number that cannot be right
    report: str = ""  # the form for a report
    report_open: bool = False
    reported: bool = False
    link: str = ""  # the last part of the address
    reasons: Sequence[str] = ()  # what the shopper can say is wrong now
    help_given: Mapping[str, str] | None = None  # what could not be sent
    help_trouble: str = ""  # the word for what is wrong with the photos
    reviews: Mapping[UUID, Record] = field(default_factory=dict)  # by product
    review_given: Mapping[str, str] | None = None
    review_trouble: str = ""
    answer_given: Mapping[str, str] | None = None
    papers: Sequence[Record] = ()  # receipts, the oldest first
    sells: bool = False  # so that the same can be ordered again


def order_page(
    order: Record,
    around: Around,
    language: Language,
    known: list[Language],
) -> str:
    """The private page of one order."""
    words, now, currency = WORDS[language], datetime.now(UTC), order["currency"]
    title, text = next_words(order, words, currency)
    pays = order["step"] in ("to_pay", "to_check") and order["payment"]["kind"] != "cash"
    lines = [
        (
            f"{one['quantity']} {TIMES} {one['product_name']}"
            f"{f' ({one["variant_label"]})' if one['variant_label'] else ''}",
            money(one["line_total_minor"], currency),
        )
        for one in order["items"]
    ]
    cost = order["delivery"]["price_minor"]
    if used := order.get("discount"):
        lines.append(_discount(used["word"], used["minor"], currency, words))
    lines += [
        (
            _delivery_line(order["delivery"], words),
            money(cost, currency) if cost else words["free"],
        ),
        (words["total"], money(order["total_minor"], currency)),
    ]
    until = order["details_until"]
    who = ""
    if until and until > now and order["customer_name"]:
        given = words["for"].format(
            name=_initials(order["customer_name"]), phone=order["customer_phone"][-3:]
        )
        who = f'<p class="soft">{e(given)}</p>'
    said = f'<p class="box warn" role="status">{words["reported"]}</p>' if around.reported else ""
    if around.closed:
        said += f'<p class="box warn"><strong>{words["closed"]}</strong></p>'
    pay = ""
    if pays:
        pay = _pay_box(
            order, words, currency, language, around.typed,
            closed=around.closed, changed=around.pay_changed,
        )  # fmt: skip
    asked = requests_box(order, language, times(order.get("requests", []), "at", now, words))
    receipts = "".join(
        f'<a class="go" href="/-/order/{around.link}/receipt/{one["number"]}?lang={language}">'
        f"{words[PAPERS[one['kind']]].format(number=one['number'])}</a>"
        for one in around.papers
    )
    again = ""
    if around.sells and order["step"] in ("delivered", "canceled"):
        again = again_form(around.link, order["number"], language)
    keep = ""
    if order["step"] == "to_pay" and order["pay_until"] > now:
        keep = f"<p>{words['keep'].format(time=_left(order['pay_until'], now, words))}</p>"
    other, name = OTHER[language]
    switch = f'<p><a href="?lang={other}" lang="{other}">{name}</a></p>' if other in known else ""
    body = (
        f"{said}{asked}<p>{e(text)}</p>{_money_notes(order, words, currency)}{pay}{keep}"
        f"{_save_link(around.address, words)}"
        f'<section class="box"><h2>{words["products"]}</h2>{rows(lines, "sum")}{who}'
        f"{receipts}</section>"
        f'<section class="box"><h2>{words["happened"]}</h2>{_steps(order, now, words)}</section>'
        f"{help_form(order, around.reasons, language, around.help_given, around.help_trouble)}"
        f"{how_was_it(order, language, around.answer_given)}"
        f"{review_box(order, around.reviews, language, around.review_given, around.review_trouble)}"
        f"{again}"
        f"{_contact(order, around.about, words, around.closed)}"
        f"{_cancel(words, language) if order['step'] == 'to_pay' else ''}"
        f"<details{' open' if around.report_open else ''}><summary>{words['report']}</summary>"
        f"{around.report}</details>{switch}"
    )
    over = words["order"].format(number=order["number"])
    return page(language, around.store, title, body, over=over)
