"""Help with an order, "How was it?", and "My orders" (contracts/shopper-pages.md).

Every text from an owner or a shopper is made safe with `e`.
"""

import html
from collections.abc import Mapping, Sequence
from datetime import datetime

from store_builder.commerce.order_steps import money_to_return
from store_builder.commerce.requests import MOST_TEXT, can_answer
from store_builder.core.database import Language, Record
from store_builder.shopping.looks import TIMES, money
from store_builder.shopping.words import WORDS
from store_builder.workspaces.text import clean_text

e = html.escape
LINE = "item-"  # and the number of a line of the order


def line_name(line: Record) -> str:
    return f"{line['product_name']}{f' ({line["variant_label"]})' if line['variant_label'] else ''}"


def chosen(given: Mapping[str, str]) -> dict[int, int]:
    """How many of each line. Anything strange becomes a number that no line has."""
    found = {}
    for key, value in given.items():
        index = key.removeprefix(LINE)
        if key.startswith(LINE) and index.isdecimal() and value != "0":
            quantity = int(value) if value.isdecimal() and len(value) < 4 else -1
            found[int(index[:4])] = quantity
    return found


def written(given: Mapping[str, str]) -> str:
    return clean_text(given.get("text", ""))


def help_form(
    order: Record,
    reasons: Sequence[str],
    language: Language,
    given: Mapping[str, str] | None = None,
    trouble: str = "",
) -> str:
    """Closed until somebody needs it, or open again with what was wrong."""
    if not reasons:
        return ""
    words, typed = WORDS[language], given or {}
    said = words[trouble or "help_wrong"]
    alert = f'<p class="problem" role="alert">{said}</p>' if given else ""
    picks = "".join(
        f'<label class="pick"><input type="radio" name="reason" value="{one}" required'
        f"{' checked' if typed.get('reason') == one else ''}>"
        f"<span>{words[f'reason_{one}']}</span></label>"
        for one in reasons
    )
    single = len(order["items"]) == 1
    lines = ""
    for index, line in enumerate(order["items"]):
        name = f"{LINE}{index}"
        now = typed.get(name, "1" if single and line["quantity"] == 1 else "0")
        options = "".join(
            f"<option{' selected' if str(number) == now else ''}>{number}</option>"
            for number in range(line["quantity"] + 1)
        )
        lines += (
            f'<label for="{name}">{e(line_name(line))}</label>'
            f'<select id="{name}" name="{name}">{options}</select>'
        )
    return (
        f"<details{' open' if given else ''}><summary>{words['help']}</summary>{alert}"
        f'<form method="post" enctype="multipart/form-data" action="?lang={language}">'
        f"<fieldset><legend>{words['help_what']}</legend>{picks}</fieldset>"
        f"<fieldset><legend>{words['help_which']}</legend>{lines}</fieldset>"
        f'<label for="help-text">{words["help_text"]}</label>'
        f'<textarea id="help-text" name="text" maxlength="{MOST_TEXT}">'
        f"{e(typed.get('text', ''))}</textarea>"
        f'<label for="photos">{words["photos"]} <small>{words["photos_help"]}</small></label>'
        '<input id="photos" name="photos" type="file" accept="image/jpeg,image/png,image/webp" '
        "multiple>"
        f'<button name="do" value="help">{words["help_send"]}</button></form></details>'
    )


def requests_box(order: Record, language: Language, said: Mapping[datetime, str]) -> str:
    """Every request with its answer, and what happens next. `said` has the times in words."""
    words, names, shown = WORDS[language], {}, ""
    for line in order["items"]:
        names[line["product_id"], line["variant_id"]] = line_name(line)
    for one in reversed(order.get("requests", [])):
        what = ", ".join(
            f"{i['quantity']} {TIMES} {names[i['product_id'], i['variant_id']]}"
            for i in one["items"]
        )
        state = one["state"]
        if state == "asked":
            now = words["help_asked"]
        elif state == "refused":
            now = words["help_refused"]
        elif one["way"] == "replace":
            now = words["help_replace" if state == "accepted" else "help_done"]
        else:
            waits = state == "accepted" and money_to_return(order)
            price = money(one["money_minor"], order["currency"])
            now = words["help_money" if waits else "help_money_sent"].format(price=price)
        reply = f'<p class="text">“{e(one["reply"])}”</p>' if one.get("reply") else ""
        text = f'<p class="text soft">“{e(one["text"])}”</p>' if one["text"] else ""
        if one.get("photos"):
            text += f'<p class="soft">{words["photos_sent"].format(n=one["photos"])}</p>'
        again = f"<p>{words['help_report']}</p>" if state == "refused" else ""
        shown += (
            f"<p><strong>{words[f'reason_{one["reason"]}']}</strong>: {e(what)}"
            f" <small>{said[one['at']]}</small></p>{text}<p><strong>{now}</strong></p>"
            f"{reply}{again}"
        )
    if not shown:
        return ""
    return f'<section class="box warn"><h2>{words["help_title"]}</h2>{shown}</section>'


def how_was_it(order: Record, language: Language, given: Mapping[str, str] | None = None) -> str:
    words, typed = WORDS[language], given or {}
    if "answer" in order:
        return f'<p class="soft">{words["was_thanks"]}</p>'
    if not can_answer(order):
        return ""
    alert = f'<p class="problem" role="alert">{words["was_wrong"]}</p>' if given else ""
    picks = "".join(
        f'<label class="pick"><input type="radio" name="good" value="{value}" required'
        f"{' checked' if typed.get('good') == value else ''}><span>{words[key]}</span></label>"
        for value, key in (("yes", "was_good"), ("no", "was_bad"))
    )
    return (
        f'<section class="box"><h2>{words["was"]}</h2>{alert}'
        f'<form method="post" action="?lang={language}">'
        f'<fieldset><legend class="soft">{words["was_who"]}</legend>{picks}</fieldset>'
        f'<label for="was-text">{words["was_text"]}</label>'
        f'<textarea id="was-text" name="text" maxlength="{MOST_TEXT}">'
        f"{e(typed.get('text', ''))}</textarea>"
        f'<button name="do" value="answer">{words["was_send"]}</button></form></section>'
    )


def again_form(link: str, number: int, language: Language) -> str:
    words = WORDS[language]
    hidden = f'<span class="hidden"> {words["order"].format(number=number)}</span>'
    return (
        f'<form method="post" action="/-/orders?lang={language}">'
        f'<input type="hidden" name="order" value="{e(link)}">'
        f'<button class="second" name="do" value="again">{words["again"]}{hidden}</button></form>'
    )


def orders_list(
    orders: Sequence[tuple[str, Record]], language: Language, said: Mapping[datetime, str],
    *, sells: bool,
) -> str:  # fmt: skip
    words = WORDS[language]
    if not orders:
        return f'<p>{words["mine_none"]}</p><a class="go" href="/">{words["back"]}</a>'
    shown = ""
    for link, one in orders:
        number = words["order"].format(number=one["number"])
        what = ", ".join(f"{i['quantity']} {TIMES} {line_name(i)}" for i in one["items"])
        total = money(one["total_minor"], one["currency"])
        again = again_form(link, one["number"], language) if sells else ""
        shown += (
            f'<section class="box"><h2>{number}</h2><p class="soft">{said[one["created_at"]]} · '
            f"{total} · {words[f'place_{one["step"]}']}</p><p>{e(what)}</p>"
            f'<a class="go" href="/-/order/{e(link)}">{words["open"]}'
            f'<span class="hidden"> {number}</span></a>{again}</section>'
        )
    return (
        f'<p class="soft">{words["mine_text"]}</p>{shown}'
        f'<form method="post" action="/-/orders?lang={language}">'
        f'<button class="plain" name="do" value="forget">{words["mine_forget"]}</button>'
        f'<button class="plain" name="do" value="forget-details">{words["forget_details"]}</button>'
        "</form>"
    )


def missing_page(missing: Sequence[str], language: Language) -> str:
    """What is not sold any more, or not in this number. Everything else is in the cart."""
    words = WORDS[language]
    lines = "".join(f"<li>{e(one)}</li>" for one in missing)
    return (
        f'<div class="box warn"><p>{words["again_missing"]}</p><ul>{lines}</ul></div>'
        f'<p>{words["again_prices"]}</p><a class="go" href="/cart">{words["to_cart"]}</a>'
    )
