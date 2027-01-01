"""The pages below /-/ that belong to buying (contracts/shopper-pages.md).

They work without JavaScript and load nothing. A store's own design can neither see nor change them.
"""

import asyncio
import html
import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlsplit
from uuid import UUID

from fastapi import APIRouter, Request, Response

from store_builder.commerce import product_reviews
from store_builder.commerce.carts import (
    CartView,
    Wish,
    describe,
    find_cart,
    look_at,
    put_item,
    set_code,
)
from store_builder.commerce.codes import phone_print, plain_word
from store_builder.commerce.order_steps import cancel_unpaid, clean_reference, report_payment
from store_builder.commerce.orders import place_real_order
from store_builder.commerce.requests import ask, reasons_now, say_how_it_was
from store_builder.commerce.selling import is_real, takes, ways
from store_builder.commerce.shop_api import (
    COOKIE,
    MOST_CHANGES,
    MOST_ORDERS,
    MOST_ORDERS_OF_ONE,
    count_person,
    remember_cart,
    too_many_codes,
)
from store_builder.commerce.stock import pieces_of
from store_builder.commerce.storefront_routes import reviews_at
from store_builder.core.config import Settings
from store_builder.core.database import HostedData, Language, NewsData, Record, StoreData, TrustData
from store_builder.core.errors import AppError
from store_builder.core.limits import (
    MOST_PER_CLIENT,
    MOST_PER_STORE,
    Counter,
    of_a_store,
    visitor_of,
)
from store_builder.images.files import as_png
from store_builder.mail.news import PLACE, ask_reader, is_open
from store_builder.mail.orders import LOGO
from store_builder.previews.pages import protected
from store_builder.shopping import uploads
from store_builder.shopping.details import Details, read_details
from store_builder.shopping.device import (
    forget,
    forget_details,
    keep_details,
    kept_details,
    orders_here,
    remember,
)
from store_builder.shopping.forms import (
    Around,
    check_page,
    details_form,
    order_page,
    times,
    trouble_words,
)
from store_builder.shopping.help import chosen, line_name, missing_page, orders_list, written
from store_builder.shopping.links import link_of, order_of
from store_builder.shopping.looks import money, page, rows
from store_builder.shopping.receipt import receipt_page
from store_builder.shopping.reviews import reviews_page
from store_builder.shopping.uploads import has_files
from store_builder.shopping.words import WORDS
from store_builder.trust.pages import (
    MOST_BYTES,
    POLICY,
    checked_report,
    languages,
    read_form,
    report_form,
    too_many_reports,
)
from store_builder.trust.pages import WORDS as REPORT_WORDS

CURRENT_LOGO: Record = {"kind": "logo", "current": True, "status": "kept"}
NEWS_KEY = re.compile(r"[0-9a-f]{32}")
one_logo = asyncio.Semaphore(1)  # drawing needs memory
MOST_CHANGES_OF_ONE = 60  # a minute, for one visitor, and without the orders
MOST_NUMBERS_OF_ONE = 10  # payment numbers
MOST_REQUESTS_OF_ONE = 5  # for help
MOST_FORMS_WITH_PHOTOS = 3  # a minute, of one visitor
MOST_FIELDS = 110  # an order has up to 100 lines, and each can be a field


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
        f'<section class="box"><h2>{words["delivery"]}</h2>{rows(ways_to_get)}</section>'
        f'<section class="box"><h2>{words["pay"]}</h2>{rows(ways_to_pay)}'
        f"<p>{words['directly']}</p></section>"
        f'<section class="box warn"><strong>{words["secret"]}</strong></section>'
        f'<section class="box"><h2>{words["returns"]}</h2><p>{back} {words["wrong"]}</p>'
        f'<p class="text">{html.escape(selling["returns"])}</p></section>'
        f'{ask}<a class="go" href="/-/contact">{words["contact"]}</a>'
    )


def shopping_routes(settings: Settings, visits: Counter) -> APIRouter:
    """For the program that shows stores."""
    router = APIRouter(tags=["shopping"])
    base = re.escape(urlsplit(settings.shops_origin).netloc)
    address = re.compile(rf"([a-z0-9-]{{1,63}})\.{base}")
    scheme = urlsplit(settings.shops_origin).scheme

    async def open_store(request: Request) -> StoreData | None:
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        return await hosted.open_shop(host[1]) if host else None

    def spoken(request: Request, usual: str | None) -> Language:
        wanted = request.query_params.get("lang") or usual
        return "so" if wanted == "so" and "so" in languages(settings) else "en"

    def answer(shown: str, status: int = 200) -> Response:
        return protected(Response(shown, status, media_type="text/html"), POLICY)

    def private(response: Response) -> Response:
        """A store's own code runs at the same address, and must learn nothing from these pages."""
        response = protected(response, POLICY)
        # Never the private link: neither in the address that a next page sees, nor in the history.
        response.headers["Referrer-Policy"] = "origin"
        # A page of the store that opens this one in a window cannot look into it.
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        return response

    def shown_page(shown: str, status: int = 200) -> Response:
        return private(Response(shown, status, media_type="text/html"))

    def lead(place: str) -> Response:
        return private(Response(status_code=303, headers={"Location": place}))

    def leading_to(request: Request, store: StoreData, order: Record) -> Response:
        """To the page of an order that was placed on this device."""
        answered = lead(f"/-/order/{link_of(settings, store.store_id, order['_id'])}")
        return remember(settings, store, request, answered, order)

    def nothing(language: Language = "en") -> Response:
        return answer(page(language, "Store Builder", WORDS[language]["nothing"], ""), 404)

    def refused(request: Request, kinds: list[tuple[str, int, int]]) -> bool:
        """Whether there were too many visits. The visitor comes first, as in shop_api.py."""
        host = request.headers.get("host", "").partition(".")[0]
        limits = [(f"{kind} {host}", of_a_store(most, settings.traffic)) for kind, _, most in kinds]
        if visitor := visitor_of(request):
            limits = [(f"{kind} of {visitor}", most) for kind, most, _ in kinds] + limits
        return not all(visits.allows(name, most) for name, most in limits)

    def by_a_script(request: Request) -> bool:
        """These pages are only opened by people. Browsers say what a page is loaded for."""
        return request.headers.get("sec-fetch-dest", "document") != "document"

    async def names(store: StoreData) -> tuple[str, str]:
        """The store's own name, and its currency."""
        brand = await store.find_one("brand_profiles", {"status": "approved"}) or {}
        sold = await store.find_one("products", {"status": "approved"}) or {}
        return brand.get("name", ""), sold.get("currency", "USD")

    async def form_of(
        request: Request, language: Language, name: str, most: int = 10
    ) -> dict[str, str] | Response:
        """What was typed, or the answer if it cannot be accepted."""
        words = WORDS[language]
        if request.headers.get("origin") != f"{scheme}://{request.headers.get('host', '')}":
            return shown_page(page(language, name, words["origin"], ""), 403)
        size = request.headers.get("content-length", "")
        if not re.fullmatch(r"\d{1,6}", size) or int(size) > MOST_BYTES:
            return shown_page(page(language, name, words["long"], ""), 413)
        try:
            return read_form(await request.body(), most)
        except ValueError:
            return {}

    def too_often(language: Language, name: str) -> Response:
        words = WORDS[language]
        body = f"<p>{words['often_text']}</p>"
        return shown_page(page(language, name, words["often"], body), 429)

    @router.get(LOGO)
    async def logo(request: Request) -> Response:
        """As PNG, because some email programs show no WebP (013, FR-1229)."""
        store = await open_store(request)
        found = await store.find_one("store_images", CURRENT_LOGO) if store else None
        if found is None or "data" not in found:
            return protected(Response(status_code=404), POLICY)
        async with one_logo:
            data = await asyncio.to_thread(as_png, bytes(found["data"]))
        headers = {"Cache-Control": "public, max-age=86400"}
        answered = protected(Response(data, media_type="image/png", headers=headers), POLICY)
        # A mailbox in a browser shows it on another website.
        answered.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
        return answered

    async def reader_of(request: Request, key: str) -> tuple[StoreData, Record | None] | None:
        """Also while the store is closed, because leaving must always work."""
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        shop = await hosted.any_shop(host[1]) if host else None
        if shop is None or by_a_script(request) or not NEWS_KEY.fullmatch(key):
            return None
        news: NewsData = request.app.state.news
        return shop[0], await news.by_key(shop[0].store_id, key)

    @router.get(PLACE + "{key}")
    async def reader(request: Request, key: str) -> Response:
        """One page for saying yes and for leaving. Opening it changes nothing."""
        if (found := await reader_of(request, key)) is None:
            return nothing()
        store, one = found
        language = spoken(request, "so" if one and one["words"].endswith("/so") else None)
        words, (name, _) = WORDS[language], await names(store)
        title, shop = words["news_title"].format(store=name), html.escape(name)
        if one is None:
            return shown_page(page(language, name, title, f"<p>{words['news_over']}</p>"), 410)
        asked = one["state"] == "asked"
        says = words["news_ask" if asked else "news_reads"].format(store=shop)
        do, button = ("yes", words["news_yes"]) if asked else ("stop", words["news_stop"])
        body = (
            f'<p>{says}</p><form method="post" action="{PLACE}{key}?lang={language}">'
            f'<button name="do" value="{do}">{button}</button></form>'
        )
        return shown_page(page(language, name, title, body))

    @router.post(PLACE + "{key}")
    async def reader_says(request: Request, key: str) -> Response:
        if (found := await reader_of(request, key)) is None:
            return nothing()
        store, one = found
        language = spoken(request, None)
        words, (name, _) = WORDS[language], await names(store)
        given = await form_of(request, language, name)
        if isinstance(given, Response):
            return given
        if refused(request, [("form", MOST_CHANGES_OF_ONE, MOST_CHANGES)]):
            return too_often(language, name)
        news: NewsData = request.app.state.news
        says, title = words["news_over"], words["news_title"].format(store=name)
        if one and given.get("do") == "stop":
            await news.end(one["_id"])
            says = words["news_off"]
        elif one and given.get("do") == "yes" and is_open(settings, await store.about()):
            await news.confirm(one["_id"], datetime.now(UTC))
            says = words["news_on"]
        return shown_page(page(language, name, title, f'<p role="status">{says}</p>'))

    @router.get("/-/info")
    async def show(request: Request, product: str = "") -> Response:
        store = await open_store(request)
        if store is None or not is_real(about := await store.about()):
            return nothing()
        language = spoken(request, about.get("language"))
        name, currency = await names(store)
        question = f"/-/ask?product={quote(product[:140])}" if product else ""
        words = WORDS[language]
        body = info(await ways(store), currency, words, question)
        return answer(page(language, name, words["info"], body))

    async def begin(
        request: Request, store: StoreData, language: Language, name: str
    ) -> tuple[Record, CartView] | Response:
        """The cart that is ordered now, or where the shopper goes instead."""
        words = WORDS[language]
        taken = await takes(store)
        if taken == "example":
            body = (
                f"<p>{words['example_text']}</p>"
                f'<a class="go" href="/">{words["example_back"]}</a>'
                f'<a class="go" href="{html.escape(settings.workspace_origin)}/prices">'
                f"{words['example_prices']}</a>"
            )
            return shown_page(page(language, name, words["example"], body))
        cart = await find_cart(store, request.cookies.get(COOKIE))
        if cart and cart["status"] == "ordered":
            order = await store.find_one("orders", {"cart_id": cart["_id"], "is_test": False})
            if order and request.method == "POST":  # a second press, or a lost connection
                return leading_to(request, store, order)
        match taken:
            case "tests":
                return nothing(language)
            case "nothing":
                body = (
                    f"<p>{words['no_orders_text']}</p>"
                    f'<a class="go" href="/-/contact">{words["contact"]}</a>'
                )
                return shown_page(page(language, name, words["no_orders"], body), 409)
        if cart is None or cart["status"] != "open":
            return lead("/cart")
        seen = await describe(store, cart["items"], cart.get("code"))
        # The cart says itself what is missing.
        return (cart, seen) if seen.items and seen.can_order else lead("/cart")

    @router.get("/-/order")
    async def order_form(request: Request) -> Response:
        store = await open_store(request)
        if store is None or by_a_script(request):
            return nothing()
        about = await store.about()
        language = spoken(request, about.get("language"))
        name, _ = await names(store)
        if refused(request, [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]):
            return too_often(language, name)
        found = await begin(request, store, language, name)
        if isinstance(found, Response):
            return found
        mine = kept_details(settings, store, request)
        body = details_form(
            Details({**mine, "code": found[1].code or ""}),
            await ways(store),
            found[1],
            language,
            about,
            languages(settings),
            remembered=bool(mine),
            news=is_open(settings, about),
        )
        return shown_page(page(language, name, WORDS[language]["where"], body))

    @router.post("/-/order")
    async def order(request: Request) -> Response:
        store = await open_store(request)
        if store is None or by_a_script(request):
            return nothing()
        about = await store.about()
        language = spoken(request, about.get("language"))
        words, (name, _) = WORDS[language], await names(store)
        given = await form_of(request, language, name)
        if isinstance(given, Response):
            return given
        kinds = [("form", MOST_CHANGES_OF_ONE, MOST_CHANGES)]
        if given.get("do") == "order":
            kinds.append(("order", MOST_ORDERS_OF_ONE, MOST_ORDERS))
        if refused(request, kinds):
            return too_often(language, name)
        if given.get("do") == "forget-details":
            return forget_details(lead(f"/-/order?lang={language}"))
        found = await begin(request, store, language, name)
        if isinstance(found, Response):
            return found
        (cart, seen), selling, spoken_here = found, await ways(store), languages(settings)
        code, trouble = seen.code or "", ""
        if "code" in given and (typed_code := plain_word(given["code"])) != code:
            code = typed_code
            try:
                if code and await too_many_codes(request, store.store_id):
                    trouble = words["code_often"]
                else:
                    seen = await set_code(store, request.cookies.get(COOKIE), code)
            except AppError as problem:
                if problem.body.code not in words:
                    return lead("/cart")  # it is empty, or was ordered in this moment
                tried = await describe(store, cart["items"], code)
                trouble = trouble_words(tried, words)
        details = read_details(given, selling, seen, words)
        details.given["code"] = code[:40]
        details.given["keep"] = "yes" if given.get("keep") == "yes" else ""
        news = is_open(settings, about)
        details.given["news"] = "yes" if news and given.get("news") == "yes" else ""
        if details.given["news"] and not details.given["email"]:
            details.problems["email"] = words["news_email"]
        if trouble:
            details.problems["code"] = trouble
        elif details.phone and code:
            # Some codes work once for each number, which is only known now.
            phone = phone_print(settings, store.store_id, details.phone)
            seen = (await look_at(store, cart["items"], code, phone)).view
        if given.get("do") == "change" or details.problems:
            if given.get("do") == "change":
                details.problems.clear()
            body = details_form(details, selling, seen, language, about, spoken_here, news=news)
            status = 422 if details.problems else 200
            return shown_page(page(language, name, words["where"], body), status)

        def check(changed: bool) -> Response:
            body = check_page(details, seen, language, about, spoken_here, changed=changed)
            status = 409 if changed else 200
            return shown_page(page(language, name, words["right"], body), status)

        if given.get("do") != "order":
            return check(False)
        if given.get("agreed") != details.agreed(seen):
            return check(True)
        phone = phone_print(settings, store.store_id, details.phone)
        buyer = replace(details.buyer(language, selling), phone_print=phone)
        token = request.cookies.get(COOKIE)
        try:
            made = await place_real_order(store, token, seen.price_check, buyer)
        except AppError as problem:
            if problem.status != 409:
                return too_often(language, name)
            return lead("/cart")  # something was sold in this moment. The cart says what.
        count_person(request, store, "orders")
        if details.given["news"]:
            await ask_reader(store, buyer.email, language)
        answered = leading_to(request, store, made)
        if details.given["keep"]:
            keep_details(settings, store, answered, details.given)
        return answered

    async def placed(request: Request, link: str) -> tuple[StoreData, Record, bool] | None:
        """The order behind a private link, and whether its store is closed.

        A shopper who has paid finds the page also when the store takes no orders any more.
        """
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        shop = await hosted.any_shop(host[1]) if host else None
        if shop is None or by_a_script(request):
            return None
        store, is_open = shop
        order_id: UUID | None = order_of(settings, store.store_id, link)
        found = await store.find_one("orders", {"_id": order_id}) if order_id else None
        return (store, found, not is_open) if found and not found["is_test"] else None

    async def around(
        request: Request, store: StoreData, one: Record, *, closed: bool, name: str
    ) -> Around:
        payment, now = one["payment"], (await ways(store))["methods"]
        same = ("kind", "service", "number", "name")
        still = any(all(a.get(k) == payment.get(k) for k in same) for a in now if a["on"])
        return Around(
            store=name,
            about=await store.about(),
            address=f"{scheme}://{request.headers['host']}{request.url.path}",
            closed=closed,
            pay_changed=not still,
            link=request.path_params["link"],
            reasons=reasons_now(one, (await ways(store))["return_days"], datetime.now(UTC)),
            papers=await store.find(
                "receipts", {"order_id": one["_id"]}, sort=[("number", 1)], limit=100
            ),
            reviews=await product_reviews.of_order(store, one),
            sells=not closed and await takes(store) == "real",
        )

    @router.get("/-/order/{link}")
    async def follow(request: Request, link: str) -> Response:
        found = await placed(request, link)
        if found is None:
            return nothing()
        store, one, closed = found
        language = spoken(request, one["language"])
        name, _ = await names(store)
        if refused(request, [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]):
            return too_often(language, name)
        about = await around(request, store, one, closed=closed, name=name)
        about.report = report_form(REPORT_WORDS[language], {}, do="report")
        return shown_page(order_page(one, about, language, languages(settings)))

    @router.get("/-/order/{link}/receipt/{number}")
    async def receipt(request: Request, link: str, number: str) -> Response:
        """Only for whoever has the private link of this order."""
        found = await placed(request, link)
        if found is None or not re.fullmatch(r"[1-9]\d{0,8}", number):
            return nothing()
        store, one, _ = found
        language = spoken(request, one["language"])
        name, _ = await names(store)
        if refused(request, [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]):
            return too_often(language, name)
        which = {"order_id": one["_id"], "number": int(number)}
        paper = await store.find_one("receipts", which)
        if paper is None:
            return nothing(language)
        back = f"/-/order/{link}?lang={language}"
        return shown_page(receipt_page(paper, name, language, back))

    @router.post("/-/order/{link}")
    async def change(request: Request, link: str) -> Response:
        found = await placed(request, link)
        if found is None:
            return nothing()
        store, one, closed = found
        language = spoken(request, one["language"])
        name, _ = await names(store)
        photos: list[bytes] = []
        trouble = ""
        if has_files(request):
            # Counted before anything is read, because photos are large.
            if refused(request, [("photos", MOST_FORMS_WITH_PHOTOS, MOST_CHANGES)]):
                return too_often(language, name)
            if request.headers.get("origin") != f"{scheme}://{request.headers.get('host', '')}":
                return shown_page(page(language, name, WORDS[language]["origin"], ""), 403)
            try:
                given, photos, trouble = await uploads.read(request, MOST_FIELDS)
            except uploads.TooLarge:
                body = f"<p>{WORDS[language]['photos_long']}</p>"
                return shown_page(page(language, name, WORDS[language]["long"], body), 413)
        else:
            typed_form = await form_of(request, language, name, MOST_FIELDS)
            if isinstance(typed_form, Response):
                return typed_form
            given = typed_form
        do = given.pop("do", "")
        kinds = {"paid": ("number", MOST_NUMBERS_OF_ONE), "help": ("help", MOST_REQUESTS_OF_ONE)}
        kind, most = kinds.get(do, ("form", MOST_CHANGES_OF_ONE))
        if refused(request, [(kind, most, MOST_CHANGES)]):
            return too_often(language, name)
        about = await around(request, store, one, closed=closed, name=name)
        reporting, status = REPORT_WORDS[language], 422
        about.report = report_form(reporting, {}, do="report")
        reference = clean_reference(typed := given.get("reference", ""))
        done = do == "cancel" or (do == "paid" and reference is not None)
        if do == "cancel":
            await cancel_unpaid(store, one["_id"])
        elif do == "paid" and reference:
            await report_payment(store, one["_id"], reference)
        elif do == "help":
            done = not trouble and await ask(
                store, one["_id"], given.get("reason", ""), chosen(given), written(given), photos
            )
            about.help_given, about.help_trouble = given, trouble
        elif do == "review":
            review_trouble = await product_reviews.write(store, one, given, language)
            done = review_trouble is None
            about.review_given, about.review_trouble = given, review_trouble or ""
        elif do == "take-back":
            done = await product_reviews.take_back(store, one, given.get("product", ""))
        elif do == "answer":
            good = {"yes": True, "no": False}.get(given.get("good", ""))
            done = good is not None and await say_how_it_was(
                store, one["_id"], good, written(given)
            )
            about.answer_given = given
        if done:
            # The page says what counts now, also if somebody else was faster.
            asked = f"?lang={language}" if language != one["language"] else ""
            return lead(f"/-/order/{link}{asked}")
        if do == "report":
            about.report_open = True
            report, now = checked_report(given), datetime.now(UTC)
            if report is None:
                about.report = report_form(reporting, given, reporting["wrong"], do="report")
            elif await too_many_reports(request, store.store_id, now):
                about.report, status = (
                    report_form(reporting, given, reporting["often"], do="report"),
                    429,
                )
            else:
                trust: TrustData = request.app.state.trust
                await trust.add_report(
                    store.store_id, {**report, "order_number": one["number"]}, now
                )
                about.report_open, about.reported, status = False, True, 200
        elif do == "paid":
            about.typed = typed[:100]
        return shown_page(order_page(one, about, language, languages(settings)), status)

    @router.get("/-/reviews")
    async def reviews(request: Request, product: str = "") -> Response:
        """Also for stores from before, whose own pages do not show them."""
        store = await open_store(request)
        if store is None or not is_real(about := await store.about()):
            return nothing()
        language = spoken(request, about.get("language"))
        name, _ = await names(store)
        if refused(request, [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]):
            return too_often(language, name)
        try:
            found, shown = await reviews_at(store, product[:140])
        except AppError:
            return nothing(language)
        title = f"{WORDS[language]['all_reviews']}: {found['name']}"
        body = reviews_page(found["name"], found["slug"], shown, language)
        return answer(page(language, name, title, body))

    @router.get("/-/orders")
    async def my_orders(request: Request) -> Response:
        """The orders of this device, without an account (FR-449)."""
        found = await visited(request)
        if isinstance(found, Response):
            return found
        store, language, name, sells = found
        mine, words = await orders_here(settings, store, request), WORDS[language]
        if not mine and not is_real(await store.about()):
            return nothing(language)  # a test store has no such orders
        said = times([one for _, one in mine], "created_at", datetime.now(UTC), words)
        body = orders_list(mine, language, said, sells=sells)
        return shown_page(page(language, name, words["mine"], body))

    async def visited(request: Request) -> tuple[StoreData, Language, str, bool] | Response:
        """The store, also a closed one, and whether the same can be ordered there again."""
        host = address.fullmatch(request.headers.get("host", ""))
        hosted: HostedData = request.app.state.hosted
        shop = await hosted.any_shop(host[1]) if host else None
        if shop is None or by_a_script(request):
            return nothing()
        store, is_open = shop
        language = spoken(request, (await store.about()).get("language"))
        name, _ = await names(store)
        if refused(request, [("cart", MOST_PER_CLIENT, MOST_PER_STORE)]):
            return too_often(language, name)
        return store, language, name, is_open and await takes(store) == "real"

    @router.post("/-/orders")
    async def with_my_orders(request: Request) -> Response:
        found = await visited(request)
        if isinstance(found, Response):
            return found
        store, language, name, sells = found
        given = await form_of(request, language, name)
        if isinstance(given, Response):
            return given
        if refused(request, [("form", MOST_CHANGES_OF_ONE, MOST_CHANGES)]):
            return too_often(language, name)
        if given.get("do") == "forget-details":
            return forget_details(lead("/-/orders" + ("?lang=so" if language == "so" else "")))
        if given.get("do") == "forget":
            return forget(lead("/-/orders" + ("?lang=so" if language == "so" else "")))
        order_id = order_of(settings, store.store_id, given.get("order", ""))
        order = await store.find_one("orders", {"_id": order_id}) if order_id else None
        if given.get("do") != "again" or not sells or order is None:
            return nothing(language)
        token, missing = await fill_cart(store, request.cookies.get(COOKIE), order)
        if missing:
            words = WORDS[language]
            body = missing_page(missing, language)
            answered = shown_page(page(language, name, words["again_title"], body))
        else:
            answered = lead("/cart")
        if token:
            remember_cart(answered, token)
        return answered

    return router


async def fill_cart(
    store: StoreData, token: str | None, order: Record
) -> tuple[str | None, list[str]]:
    """Puts everything of an order that is still sold into the cart, at today's price (FR-450).

    Returns the key of the cart, and what is missing. Pressed twice, it changes nothing more.
    """
    pieces = await pieces_of(store, [line["product_id"] for line in order["items"]])
    missing = []
    for line in order["items"]:
        about = {"product_id": line["product_id"], "variant_id": line["variant_id"]}
        left = pieces.get((line["product_id"], line["variant_id"]), line["quantity"])
        quantity = min(line["quantity"], left)
        if quantity < line["quantity"]:
            missing.append(line_name(line))
        if quantity == 0:
            continue
        try:
            token = (await put_item(store, token, Wish(**about, quantity=quantity))).token
        except AppError:
            if quantity == line["quantity"]:
                missing.append(line_name(line))
    return token, missing
