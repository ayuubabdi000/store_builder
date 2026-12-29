"""Writing and taking back a review, and all reviews of a product (006, FR-527 to FR-529).

Every text from a shopper or an owner is made safe with `e`.
"""

import html
from collections.abc import Mapping, Sequence
from uuid import UUID

from store_builder.commerce.product_reviews import (
    MOST_TEXT,
    PublicReview,
    average_text,
    can_write,
)
from store_builder.core.database import Language, Record
from store_builder.shopping.words import WORDS

e = html.escape
FULL, EMPTY = "\u2605", "\u2606"


def star_line(stars: int, language: Language) -> str:
    """Said in words for whoever cannot see it."""
    said = WORDS[language]["stars_of"].format(n=stars)
    return f'<span role="img" aria-label="{said}">{FULL * stars}{EMPTY * (5 - stars)}</span>'


def review_box(
    order: Record,
    mine: Mapping[UUID, Record],
    language: Language,
    given: Mapping[str, str] | None = None,
    trouble: str = "",
) -> str:
    """One part for each product of the order. Nothing until it was delivered."""
    words, shown, seen = WORDS[language], "", set()
    for line in order["items"]:
        product_id = line["product_id"]
        if product_id in seen:
            continue
        seen.add(product_id)
        name = e(line["product_name"])
        if review := mine.get(product_id):
            shown += f"<h3>{name}</h3>{_written(review, str(product_id), language)}"
        elif can_write(order):
            typed = given if given and given.get("product") == str(product_id) else None
            shown += _form(str(product_id), name, language, typed, trouble if typed else "")
    if not shown:
        return ""
    return (
        f'<section class="box"><h2>{words["reviews"]}</h2>'
        f'<p class="soft">{words["review_what"]}</p>{shown}</section>'
    )


def _written(review: Record, product: str, language: Language) -> str:
    words = WORDS[language]
    if review["state"] == "removed":
        why = (review.get("report") or {}).get("why", "")
        return f"<p>{words['review_removed'].format(why=e(why))}</p>"
    text = f'<p class="text">“{e(review["text"])}”</p>' if review["text"] else ""
    reply = review.get("reply")
    answer = f'<p class="text soft">{words["owner_says"]} “{e(reply["text"])}”</p>' if reply else ""
    return (
        f"<p>{star_line(review['stars'], language)}</p>{text}{answer}"
        f'<form method="post" action="?lang={language}">'
        f'<input type="hidden" name="product" value="{product}">'
        f'<button class="plain" name="do" value="take-back">{words["take_back"]}</button></form>'
    )


def _form(
    product: str, name: str, language: Language, given: Mapping[str, str] | None, trouble: str
) -> str:
    words, typed = WORDS[language], given or {}
    alert = f'<p class="problem" role="alert">{words[trouble]}</p>' if trouble else ""
    picks = "".join(
        f'<label class="pick"><input type="radio" name="stars" value="{n}" required'
        f"{' checked' if typed.get('stars') == str(n) else ''}>"
        f"<span>{star_line(n, language)}</span></label>"
        for n in range(5, 0, -1)
    )
    return (
        f"<details{' open' if given else ''}><summary>{name}</summary>{alert}"
        f'<form method="post" action="?lang={language}">'
        f'<input type="hidden" name="product" value="{product}">'
        f"<fieldset><legend>{words['how_many']}</legend>{picks}</fieldset>"
        f'<label for="review-{product}">{words["review_text"]} '
        f"<small>{words['review_help']}</small></label>"
        f'<textarea id="review-{product}" name="text" maxlength="{MOST_TEXT}">'
        f"{e(typed.get('text', ''))}</textarea>"
        '<label class="pick"><input type="checkbox" name="public" value="yes" required>'
        f"<span>{words['review_public']}</span></label>"
        f'<button name="do" value="review">{words["review_send"]}</button></form></details>'
    )


def reviews_page(name: str, slug: str, reviews: Sequence[PublicReview], language: Language) -> str:
    words = WORDS[language]
    back = f'<a class="go" href="/products/{e(slug)}">{words["to_product"]}</a>'
    if not reviews:
        return f"<p>{words['no_reviews']}</p>{back}"
    count = words["review_one" if len(reviews) == 1 else "review_count"].format(n=len(reviews))
    shown = ""
    for one in reviews:
        text = f'<p class="text" lang="{one.language}">{e(one.text)}</p>' if one.text else ""
        reply = (
            f'<p class="text soft"><strong>{words["owner_says"]}</strong> {e(one.reply)}</p>'
            if one.reply
            else ""
        )
        shown += (
            f'<section class="box"><p>{star_line(one.stars, language)} '
            f'<small class="soft">{one.month} · {words["bought_here"]}</small></p>{text}{reply}'
            "</section>"
        )
    return (
        f"<p><strong>{average_text(reviews)}</strong> {FULL}, {count}</p>"
        f'<p class="soft">{words["reviews_all"]}</p>{shown}{back}'
    )
