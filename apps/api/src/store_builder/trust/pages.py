"""The pages of a store that Store Builder answers itself, below /-/ (contracts/public-pages.md).

The store's own code never sees them. They need no JavaScript, and load nothing.
"""

import hashlib
import html
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import EmailStr, TypeAdapter, ValidationError

from store_builder.commerce.selling import takes
from store_builder.commerce.storefront_routes import SOLD
from store_builder.core.config import Settings
from store_builder.core.database import AccountData, HostedData, Language, Record, TrustData
from store_builder.core.limits import visitor_of
from store_builder.previews.pages import protected
from store_builder.workspaces.text import clean_line, clean_text

POLICY = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
MOST_BYTES = 10_000
MOST_REPORTS = 5  # an hour, from one address for one store
MOST_FOR_STORE = 50
_EMAIL = TypeAdapter(EmailStr)
QUESTION = {"en": "Hello, I have a question about", "so": "Salaan, waxaan wax ka weydiinayaa"}
REASONS = ("fraud", "forbidden", "copied", "harmful", "personal_data", "other")
STYLE = """body{margin:0;font:1rem/1.6 system-ui,sans-serif;color:#26302c;background:#f6f7f5}
main{max-width:38rem;margin:0 auto;padding:1.5rem 1rem 3rem}
h1{font-size:1.5rem;line-height:1.25}
h2{font-size:1.125rem;margin:1.5rem 0 .25rem}a{color:#0b4f8a}p{margin:.5rem 0}
nav a{display:inline-block;padding:.625rem .75rem .625rem 0}dt{font-weight:600;margin-top:.75rem}
dd{margin:0;overflow-wrap:anywhere}dd a{display:inline-block;padding:.625rem 0}
label{display:block;font-weight:600;margin-top:1rem}
input,select,textarea{box-sizing:border-box;width:100%;min-height:2.75rem;padding:.5rem;
font:inherit;color:inherit;background:#fff;border:1px solid #6b7671;border-radius:.375rem}
textarea{min-height:8rem}button{margin-top:1rem;min-height:2.75rem;padding:.5rem 1.25rem;
font:inherit;font-weight:600;color:#fff;background:#0b4f8a;border:0;border-radius:.375rem}
.problem{color:#8f1d14;font-weight:600}
:focus-visible{outline:3px solid #0b4f8a;outline-offset:2px}"""

WORDS: dict[Language, dict[str, Any]] = {
    "en": {
        "back": "Back to the store",
        "contact": "Contact",
        "privacy": "Privacy",
        "report": "Report this store",
        "who": "Who is behind this store",
        "name": "Name",
        "email": "Email",
        "phone": "Phone",
        "whatsapp": "WhatsApp",
        "missing": "The owner of this store has not said yet who they are.",
        "own": "This store belongs to its owner, and not to Store Builder. Store Builder takes no "
        "part in anything that you agree on with the owner.",
        "test": "Orders in this store are only tests. Nobody pays, and nothing is sent.",
        "real": "You pay the owner directly. Store Builder never receives your money.",
        "report_text": "Tell the people who run Store Builder what is wrong. The owner of the "
        "store does not see who wrote.",
        "reason": "What is wrong?",
        "reasons": ("Fraud", "Forbidden goods", "Copied brand or pictures", "Harmful or hateful",
                    "Wrong use of personal data", "Something else"),
        "what": "What did you see?",
        "your_email": "Your email address (only if you want an answer)",
        "send": "Send",
        "thanks": "Thank you",
        "thanks_text": "Your report has arrived. A person will read it.",
        "wrong": "Please choose a reason, and write up to 1,000 letters. An email address must "
        "look like name@example.com.",
        "often": "There were too many reports from here. Please try again in an hour.",
        "long": "That is too long.",
        "origin": "Please open the store and try again.",
        "privacy_parts": (
            ("What is collected", "If you place a test order: your name, your email address, and "
             "the products. If you use the cart: what is in it, for up to 7 days. If you report "
             "the store: what you write."),
            ("Why", "So that the owner of the store can see the order. A report is read by the "
             "people who run Store Builder."),
            ("Who sees it", "The owner of this store: {owner}, and people who help the "
             "owner with orders. Store Builder keeps it for them. "
             "It is not sold, and not used for advertising."),
            ("How long", "Your name and email address are deleted after 30 days, and up to 14 "
             "days later from safety copies. The order stays without them."),
            ("Your rights", "You can ask the owner for a copy, for a correction, or to delete "
             "your name and email address at once. Use the address on the contact page."),
            ("Cookies", "One cookie, which remembers your cart. If very many people come at the "
             "same time, a second one remembers for 15 minutes that you have waited already. "
             "Nobody follows you."),
            ("Counting visits", "The owner sees how many people came each day, and which products "
             "were opened. For one day we recognize a device, and at midnight we forget how. "
             "Internet addresses are not saved for this, and nobody is followed."),
        ),
        "real_privacy_parts": (
            ("What is collected", "If you order: your name, phone number, address (not if you "
             "collect it), your email address if you give one, the products, how you pay, and the "
             "payment number that you write. If you send photos of something damaged: those, "
             "without "
             "the place where you took them. If you use the cart: what is in it, for up to 7 days. "
             "If you report the store: what you write. Never a card number, a PIN, or a code."),
            ("Why", "So that the owner of the store can find your payment, deliver your order, and "
             "reach you about it. A report is read by the people who run Store Builder."),
            ("Who sees it", "The owner of this store: {owner}, and people who help the "
             "owner with orders. Store Builder keeps it for them. "
             "It is not sold, not used for advertising, and never given to an AI. Everybody who "
             "has the private address of your order sees its products and steps, but not your full "
             "name, phone number, or address."),
            ("How long", "All details about you are deleted 30 days after your order has ended, "
             "and at the latest 180 days after you ordered if it never ends. Up to 14 days later "
             "they are gone from safety copies. The order stays without them."),
            ("Your rights", "You can ask the owner for a copy, for a correction, or to delete "
             "your details as soon as your order has ended. Use the address on the contact page."),
            ("Reviews", "If you write one, everybody reads your stars, your words, and the month, "
             "but "
             "not your name. You can remove it at any time on the page of your order."),
            ("Cookies", "One remembers your cart for 7 days. If very many people come at the same "
             "time, one remembers for 15 minutes that you have waited already. One remembers "
             "which orders were placed on this device, for up to 180 days, and you can empty it "
             "under \"My orders\". Another one remembers your name, number, and address, but only "
             "if "
             "you tick the box for it, and only on your device. No program of the store can read "
             "them. Nobody follows you."),
            ("Counting visits", "The owner sees how many people came each day, and which products "
             "were opened. For one day we recognize a device, and at midnight we forget how. "
             "Internet addresses are not saved for this, and nobody is followed."),
        ),
    },
    "so": {
        "back": "Ku noqo dukaanka",
        "contact": "Xiriir",
        "privacy": "Asturnaanta",
        "report": "Ka warbixi dukaankan",
        "who": "Cidda leh dukaankan",
        "name": "Magac",
        "email": "Iimayl",
        "phone": "Telefoon",
        "whatsapp": "WhatsApp",
        "missing": "Milkiilaha dukaankani weli ma sheegin cidda uu yahay.",
        "own": "Dukaankan waxaa leh milkiilihiisa, ma aha Store Builder. Store Builder kuma jiro "
        "waxa aad milkiilaha kula heshiiso.",
        "test": "Dalabyada dukaankani waa tijaabo keliya. Cidna lacag ma bixiso, waxbana lama "
        "diro.",
        "real": "Lacagta waxaad si toos ah u siinaysaa milkiilaha. Store Builder weligeed "
        "lacagtaada ma hesho.",
        "report_text": "U sheeg dadka maamula Store Builder waxa khaldan. Milkiilaha dukaanku ma "
        "arko cidda qortay.",
        "reason": "Maxaa khaldan?",
        "reasons": ("Khiyaano", "Alaab mamnuuc ah", "Astaan ama sawirro la koobiyeeyay",
                    "Waxyeello ama nacayb", "Si khaldan u isticmaalka xogta shakhsiga ah",
                    "Wax kale"),
        "what": "Maxaad aragtay?",
        "your_email": "Ciwaanka iimaylkaaga (haddii aad jawaab rabto oo keliya)",
        "send": "Dir",
        "thanks": "Mahadsanid",
        "thanks_text": "Warbixintaadu way soo gaartay. Qof ayaa akhriyi doona.",
        "wrong": "Fadlan dooro sabab, qorna ilaa 1,000 xaraf. Ciwaanka iimaylku waa inuu u "
        "ekaado magac@example.com.",
        "often": "Warbixinno badan ayaa halkan ka yimid. Fadlan isku day mar kale saacad kaddib.",
        "long": "Aad bay u dheer tahay.",
        "origin": "Fadlan fur dukaanka oo isku day mar kale.",
        "privacy_parts": (
            ("Waxa la ururiyo", "Haddii aad dalab tijaabo ah samayso: magacaaga, ciwaanka "
             "iimaylkaaga, iyo alaabta. Haddii aad isticmaasho dambiisha: waxa ku jira, ilaa 7 "
             "maalmood. Haddii aad dukaanka ka warbixiso: waxa aad qorto."),
            ("Sababta", "Si milkiilaha dukaanku u arko dalabka. Warbixinta waxaa akhriya dadka "
             "maamula Store Builder."),
            ("Cidda aragta", "Milkiilaha dukaankan: {owner}, iyo dadka ka caawiya "
             "dalabyada. Store Builder ayaa u hayta. Lama "
             "iibiyo, xayeysiisna looma isticmaalo."),
            ("Muddada", "Magacaaga iyo iimaylkaaga waxaa la tirtiraa 30 maalmood kaddib, "
             "nuqullada badbaadadana ilaa 14 maalmood oo dheeraad ah. Dalabku wuu sii jiraa "
             "iyada oo aanay ku jirin."),
            ("Xuquuqdaada", "Waxaad milkiilaha weydiisan kartaa nuqul, sixid, ama inuu isla "
             "markiiba tirtiro magacaaga iyo iimaylkaaga. Isticmaal ciwaanka bogga xiriirka."),
            ("Cookies", "Hal cookie oo xasuusta dambiishaada. Haddii dad aad u badan isku mar "
             "yimaadaan, mid labaad wuxuu 15 daqiiqo xasuustaa inaad horay u sugtay. Cidna kuma "
             "raacdo."),
            ("Tirinta booqashada", "Milkiiluhu wuxuu arkaa inta qof ee maalin kasta timid, iyo "
             "alaabta la furay. Hal maalin ayaan qalab garanaynaa, saqda dhexena waan ilownaa. "
             "Ciwaannada internetka looma kaydiyo arrintan, cidna lama raaco."),
        ),
        "real_privacy_parts": (
            ("Waxa la ururiyo", "Haddii aad dalbato: magacaaga, telefoonkaaga, cinwaankaaga (maya "
             "haddii aad adigu soo qaadato), iimaylkaaga haddii aad bixiso, alaabta, sida aad u "
             "bixiso, iyo lambarka lacag bixinta ee aad qorto. Haddii aad dirto sawirro wax jaban: "
             "kuwaas, iyada oo laga saaray goobta lagu qaaday. Haddii aad isticmaasho dambiisha: "
             "waxa ku jira, ilaa 7 maalmood. Haddii aad dukaanka ka warbixiso: waxa aad qorto. "
             "Weligeed ma aha lambarka kaarka, PIN, ama koodh."),
            ("Sababta", "Si milkiilaha dukaanku u helo lacagtaada, u soo gaarsiiyo dalabkaaga, "
             "oo uu kaala soo xiriiro. Warbixinta waxaa akhriya dadka maamula Store Builder."),
            ("Cidda aragta", "Milkiilaha dukaankan: {owner}, iyo dadka ka caawiya "
             "dalabyada. Store Builder ayaa u hayta. Lama "
             "iibiyo, xayeysiis looma isticmaalo, AI-na lama siiyo. Qof kasta oo haysta ciwaanka "
             "gaarka ah ee dalabkaaga wuxuu arkaa alaabta iyo tallaabooyinka, laakiin ma arko "
             "magacaaga oo dhan, telefoonkaaga, ama cinwaankaaga."),
            ("Muddada", "Dhammaan xogtaada waxaa la tirtiraa 30 maalmood kaddib marka dalabkaagu "
             "dhammaado, ugu dambayn 180 maalmood kaddib markaad dalbatay haddii uusan dhammaan. "
             "Nuqullada badbaadada waxay ka baxdaa ilaa 14 maalmood oo dheeraad ah. Dalabku wuu "
             "sii jiraa iyada oo aanay ku jirin."),
            ("Xuquuqdaada", "Waxaad milkiilaha weydiisan kartaa nuqul, sixid, ama inuu tirtiro "
             "xogtaada isla marka dalabkaagu dhammaado. Isticmaal ciwaanka bogga xiriirka."),
            ("Qiimaynta", "Haddii aad mid qorto, qof walba wuxuu arkaa xiddigahaaga, erayadaada, "
             "iyo "
             "bisha, laakiin ma arko magacaaga. Waqti kasta waad ka saari kartaa bogga "
             "dalabkaaga."),
            ("Cookies", "Mid wuxuu xasuustaa dambiishaada 7 maalmood. Haddii dad aad u badan isku "
             "mar yimaadaan, mid wuxuu 15 daqiiqo xasuustaa inaad horay u sugtay. Mid kale wuxuu "
             "xasuustaa dalabyada qalabkan laga sameeyay, ilaa 180 maalmood, waadna ka tirtiri "
             "kartaa \"Dalabyadayda\". Mid kale wuxuu xasuustaa magacaaga, lambarkaaga, iyo "
             "cinwaankaaga, laakiin keliya haddii aad calaamadiso, qalabkaaga oo keliyana. "
             "Barnaamij dukaanku leeyahay ma akhrin karo. Cidna kuma "
             "raacdo."),
            ("Tirinta booqashada", "Milkiiluhu wuxuu arkaa inta qof ee maalin kasta timid, iyo "
             "alaabta la furay. Hal maalin ayaan qalab garanaynaa, saqda dhexena waan ilownaa. "
             "Ciwaannada internetka looma kaydiyo arrintan, cidna lama raaco."),
        ),
    },
}  # fmt: skip


def _page(settings: Settings, language: Language, name: str, title: str, body: str) -> str:
    words = WORDS[language]
    pages = ["contact", *(["privacy"] if settings.terms_version else []), "report"]
    query = "?lang=so" if language == "so" else ""
    links = "".join(f'<a href="/-/{page}{query}">{words[page]}</a> ' for page in pages)
    if "so" in languages(settings):
        links += (
            f'<a href="/-/{name}?lang=en" lang="en">English</a>'
            if language == "so"
            else f'<a href="/-/{name}?lang=so" lang="so">Soomaali</a>'
        )
    return (
        f'<!doctype html><html lang="{language}"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><meta name="robots" content="noindex">'
        f"<title>{html.escape(title)}</title><style>{STYLE}</style><main>"
        f'<nav><a href="/">{words["back"]}</a> {links}</nav><h1>{html.escape(title)}</h1>'
        f"{body}</main></html>"
    )


def languages(settings: Settings) -> list[Language]:
    return ["en", "so"] if "so" in settings.languages.split(",") else ["en"]


def _contact(store: Record, words: dict[str, Any], sells: bool) -> str:
    orders = words["real" if sells else "test"]
    contact = store.get("contact")
    if not contact:
        return f"<p>{words['missing']}</p><p>{orders}</p>"
    email = html.escape(contact["email"])
    parts = [
        f"<dt>{words['name']}</dt><dd>{html.escape(contact['name'])}</dd>",
        f'<dt>{words["email"]}</dt><dd><a href="mailto:{email}">{email}</a></dd>',
    ]
    if phone := contact["phone"]:
        parts.append(f'<dt>{words["phone"]}</dt><dd><a href="tel:{phone}">{phone}</a></dd>')
        if contact["whatsapp"]:
            chat = f"https://wa.me/{phone.removeprefix('+')}"
            parts.append(
                f"<dt>{words['whatsapp']}</dt>"
                f'<dd><a href="{chat}" rel="noreferrer">{phone}</a></dd>'
            )
    return f"<dl>{''.join(parts)}</dl><p>{words['own']}</p><p>{orders}</p>"


def _privacy(store: Record, words: dict[str, Any], sells: bool) -> str:
    owner = html.escape((store.get("contact") or {}).get("name", "?"))
    return "".join(
        f"<h2>{title}</h2><p>{text.format(owner=owner)}</p>"
        for title, text in words["real_privacy_parts" if sells else "privacy_parts"]
    )


def report_form(
    words: dict[str, Any], given: dict[str, str], problem: str = "", *, do: str = ""
) -> str:
    """`do` names the button, on a page that has several forms."""
    name = f' name="do" value="{do}"' if do else ""
    chosen = given.get("reason", "")
    options = "".join(
        f'<option value="{key}"{" selected" if key == chosen else ""}>{label}</option>'
        for key, label in zip(REASONS, words["reasons"], strict=True)
    )
    alert = f'<p class="problem" role="alert">{problem}</p>' if problem else ""
    text, email = (html.escape(given.get(key, "")) for key in ("text", "email"))
    return (
        f'<p>{words["report_text"]}</p>{alert}<form method="post">'
        f'<label for="reason">{words["reason"]}</label>'
        f'<select id="reason" name="reason">{options}</select>'
        f'<label for="text">{words["what"]}</label>'
        f'<textarea id="text" name="text" maxlength="1000" required>{text}</textarea>'
        f'<label for="email">{words["your_email"]}</label>'
        f'<input id="email" name="email" type="email" maxlength="254" value="{email}">'
        f"<button{name}>{words['send']}</button></form>"
    )


def read_form(body: bytes, most: int = 10) -> dict[str, str]:
    pairs = parse_qsl(body.decode(errors="replace"), keep_blank_values=True, max_num_fields=most)
    return dict(pairs)


def checked_report(given: dict[str, str]) -> Record | None:
    """The report, or None if something is missing or strange."""
    text = clean_text(given.get("text", ""))
    email = clean_line(given.get("email", ""))
    if set(given) - {"reason", "text", "email"} or given.get("reason") not in REASONS:
        return None
    if not 1 <= len(text) <= 1000:
        return None
    report: Record = {"reason": given["reason"], "text": text}
    if email:
        try:
            report["email"] = _EMAIL.validate_python(email)
        except ValidationError:
            return None
    return report


async def too_many_reports(request: Request, store_id: UUID, now: datetime) -> bool:
    """Counts one more. Only a fingerprint of the visitor's address is kept, for an hour."""
    visitor = visitor_of(request) or ""
    accounts: AccountData = request.app.state.accounts
    for name, most in ((visitor, MOST_REPORTS), ("all", MOST_FOR_STORE)):
        about = f"report\n{store_id}\n{name}\n{now:%Y%m%d%H}"
        key = hashlib.sha256(about.encode()).digest()
        if await accounts.count_attempt(key, now + timedelta(hours=1)) > most:
            return True
    return False


def trust_routes(settings: Settings) -> APIRouter:
    """For the program that shows stores. `nothing` stands for an address without a store."""
    router = APIRouter(prefix="/-", tags=["trust"])
    base = re.escape(urlsplit(settings.shops_origin).netloc)
    address = re.compile(rf"([a-z0-9-]{{1,63}})\.{base}")
    scheme = urlsplit(settings.shops_origin).scheme

    def answer(page: str, status: int = 200) -> Response:
        return protected(Response(page, status, media_type="text/html"), POLICY)

    async def store_at(request: Request) -> tuple[Record | None, Language]:
        host = address.fullmatch(request.headers.get("host", ""))
        trust: TrustData = request.app.state.trust
        store = await trust.open_store(host[1]) if host else None
        # Its own language, until the visitor chooses.
        wanted = request.query_params.get("lang") or (store or {}).get("language")
        return store, "so" if wanted == "so" and "so" in languages(settings) else "en"

    def nothing() -> Response:
        page = (
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width"><title>404</title>'
            "<main><h1>There is nothing here</h1></main></html>"
        )
        return answer(page, 404)

    @router.get("/ask")
    async def ask(request: Request, product: str = "") -> Response:
        """Leads to the owner, with the product's name already written (FR-440)."""
        store, language = await store_at(request)
        if store is None:
            return nothing()
        contact, place = store.get("contact") or {}, "/-/contact"
        if contact.get("phone") and contact.get("whatsapp"):
            hosted: HostedData = request.app.state.hosted
            shop = await hosted.open_shop(store["public_name"])
            wanted = {**SOLD, "slug": product[:140]}
            found = await shop.find_one("products", wanted) if shop else None
            if found:
                own = f"{scheme}://{request.headers['host']}/products/{found['slug']}"
                text = f"{QUESTION[language]} {found['name']}\n{own}"
                place = f"https://wa.me/{contact['phone'].removeprefix('+')}?text={quote(text)}"
        return protected(Response(status_code=303, headers={"Location": place}), POLICY)

    @router.get("/{name}")
    async def show(name: str, request: Request) -> Response:
        store, language = await store_at(request)
        ready = name in ("contact", "report") or (name == "privacy" and settings.terms_version)
        if store is None or not ready:
            return nothing()
        words = WORDS[language]
        hosted: HostedData = request.app.state.hosted
        shop = await hosted.open_shop(store["public_name"])
        # Also after an owner has stopped, because their open orders still have these details.
        sells = shop is not None and (
            await takes(shop) == "real" or bool(await shop.find_one("orders", {"is_test": False}))
        )
        bodies = {
            "contact": lambda: (words["who"], _contact(store, words, sells)),
            "privacy": lambda: (words["privacy"], _privacy(store, words, sells)),
            "report": lambda: (words["report"], report_form(words, {})),
        }
        title, body = bodies[name]()
        return answer(_page(settings, language, name, title, body))

    @router.post("/report")
    async def report(request: Request) -> Response:
        store, language = await store_at(request)
        if store is None:
            return nothing()
        words = WORDS[language]

        def again(problem: str, status: int, given: dict[str, str] | None = None) -> Response:
            body = report_form(words, given or {}, words[problem])
            return answer(_page(settings, language, "report", words["report"], body), status)

        if request.headers.get("origin") != f"{scheme}://{request.headers.get('host', '')}":
            return again("origin", 403)
        size = request.headers.get("content-length", "")
        if not re.fullmatch(r"\d{1,6}", size) or int(size) > MOST_BYTES:
            return again("long", 413)
        try:
            given = read_form(await request.body())
        except ValueError:
            given = {}
        found = checked_report(given)
        if found is None:
            return again("wrong", 422, given)
        now = datetime.now(UTC)
        if await too_many_reports(request, store["_id"], now):
            return again("often", 429, given)
        trust: TrustData = request.app.state.trust
        await trust.add_report(store["_id"], found, now)
        body = f"<p>{words['thanks_text']}</p>"
        return answer(_page(settings, language, "report", words["thanks"], body))

    return router
