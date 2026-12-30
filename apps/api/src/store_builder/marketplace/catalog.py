"""Fixed rules that turn marketplace listings into products (FR-046, FR-047).

Code does the arithmetic and checks every claim. No model is used here.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from itertools import product as combinations
from statistics import median
from typing import Any

from store_builder.marketplace.base import Candidate, Listing

MULTIPLIER = 3  # selling price for each unit of supplier price
ODD_PRICE = 3  # times the usual price of the category
MAX_VARIANTS, MAX_OPTIONS, MAX_ATTRIBUTES = 50, 3, 20
SIZE = "Size"

# Units for one US dollar. They count until sourcing/rates.py has read newer ones.
RATES_DATE = "2026-12-23"
RATES = {
    "USD": Decimal(1),
    "EUR": Decimal("0.936"),
    "GBP": Decimal("0.784"),
    "CAD": Decimal("1.437"),
    "AUD": Decimal("1.539"),
    "INR": Decimal("92.9"),
    "AED": Decimal("3.6725"),
    "KES": Decimal("130.2"),
    "NGN": Decimal("1399"),
    "ZAR": Decimal("17.79"),
    "CNY": Decimal("6.711"),
}


@dataclass(frozen=True)
class Rates:
    """What one US dollar was worth on one day."""

    day: str
    units: Mapping[str, Decimal]

    def exact(self, minor: int, source: str, target: str) -> Decimal | None:
        """Not rounded, because only the caller knows in which direction."""
        if source not in self.units or target not in self.units:
            return None
        if source == target:
            return Decimal(minor)
        return minor * self.units[target] / self.units[source]

    def text(self, source: str, target: str) -> str | None:
        """For reading, with six digits that count."""
        rate = self.exact(1, source, target)
        return None if rate is None else f"{rate:.6g}"


FIRST_RATES = Rates(RATES_DATE, RATES)

# Prices


def exchange_rate(source: str, target: str, rates: Rates = FIRST_RATES) -> Decimal | None:
    rate = rates.exact(1, source, target)
    return None if rate is None else rate.quantize(Decimal("0.000001"))


def convert(minor: int, source: str, target: str, rates: Rates = FIRST_RATES) -> int | None:
    rate = exchange_rate(source, target, rates)
    return None if rate is None else _whole(minor * rate)


def suggest_price(
    cost_minor: int,
    source: str,
    target: str,
    lowest_minor: int = 1,
    rates: Rates = FIRST_RATES,
) -> int | None:
    """The supplier's price x the multiplier, raised to the bottom of the planned range."""
    rate = exchange_rate(source, target, rates)
    return None if rate is None else max(_whole(cost_minor * rate * MULTIPLIER), lowest_minor, 1)


def _whole(amount: Decimal) -> int:
    return int(amount.quantize(Decimal(1), ROUND_HALF_UP))


def price_notes(prices: Sequence[Sequence[int]], highest_minor: int | None) -> list[str | None]:
    """A warning for each product of one category whose price looks wrong.

    Suppliers often price a whole box, which nobody can see from the numbers alone.
    """
    tops = [max(each) for each in prices]
    notes: list[str | None] = []
    for number, top in enumerate(tops):
        others = tops[:number] + tops[number + 1 :]
        odd = len(others) >= 2 and top >= ODD_PRICE * median(others)
        if odd or (highest_minor is not None and top > highest_minor):
            notes.append(
                "This price is unusually high for its category. The supplier's price may be for a "
                "large pack, so check it before you approve."
            )
        else:
            notes.append(None)
    return notes


# Choosing


def suitable(
    candidates: Iterable[Candidate],
    currency: str,
    highest_minor: int | None = None,
    max_quantity: int | None = None,
    rates: Rates = FIRST_RATES,
) -> list[Candidate]:
    """Leaves out duplicates and everything that breaks the owner's limits."""
    kept: list[Candidate] = []
    seen: set[tuple[str, ...]] = set()
    for item in candidates:
        same = (item.title.casefold(), (item.supplier_name or item.listing_id).casefold())
        listing = (item.marketplace, item.listing_id)
        if (
            same in seen
            or listing in seen
            or not within_limits(item, currency, highest_minor, max_quantity, rates)
        ):
            continue
        seen |= {same, listing}
        kept.append(item)
    return kept


def within_limits(
    item: Candidate,
    currency: str,
    highest_minor: int | None,
    max_quantity: int | None,
    rates: Rates = FIRST_RATES,
) -> bool:
    if item.price_minor is None:
        return False
    price = suggest_price(item.price_minor, item.currency, currency, rates=rates)
    if price is None or (highest_minor is not None and price > highest_minor):
        return False
    return max_quantity is None or (item.min_quantity or 1) <= max_quantity


# Names of facts

NAMES = {
    "Material": ("material", "fabric", "main material", "材质", "面料", "主要材质", "主面料成分"),
    "Color": ("color", "colour", "colors", "颜色"),
    SIZE: ("size", "sizes", "shoe size", "clothing size", "尺码", "尺寸", "鞋码"),
    "Weight": ("weight", "net weight", "重量", "克重"),
    "Fit": ("fit", "fit type", "版型"),
    "Style": ("style", "风格"),
    "Pattern": ("pattern", "pattern type", "图案"),
    "Scent": ("scent", "fragrance", "香味"),
    "Capacity": ("capacity", "容量"),
    "Height": ("height", "高度"),
}
_STANDARD = {name: standard for standard, names in NAMES.items() for name in names}
# Facts about the supplier or the trade. Shoppers never see these.
_PRIVATE = re.compile(
    r"\b(brand|model|supplier|manufacturer|moq|min(imum)? order|origin|oem|odm|sample|"
    r"customi[sz]ed|logo|supply|packaging|port|payment|lead time|certificat\w*|item n\w*|"
    r"shipping|delivery|needle detection|product name|product n(o|umber)|product code|"
    r"business type|commercial buyer|wholesale|keywords?|imported|ip licen[sc]\w*|packing|package|"
    r"printing methods?|light source|features?|functions?|occasions?|use|usage)\b|"
    r"品牌|货号|型号|产地|货源|上市|是否|用途|场合|功能|特点|包装|关键词",
    re.IGNORECASE,
)
_OFFER = re.compile(r"\b(custom\w*|oem|odm|accept)\b", re.IGNORECASE)  # to a buyer, not a fact
_NOTHING = {"no", "none", "n/a", "na", "other", "others", "false", "否", "无", "其他", "其它"}
# Not something to choose, but a way to say "ask us".
_ASK = re.compile(
    r"\b(contact|ask|consult)\b.*\b(supplier|seller|factory|us|service)\b|\b(oem|odm)\b|"
    r"\bcustom(i[sz](ed?|ation))?\b|\b(your|on|upon|per) (request|requirements?|needs?)\b|"
    r"联系|定制|咨询",
    re.IGNORECASE,
)
MOST_PARTS = 6  # a longer list was written for a search engine
# What only a test or a certificate can show, so a supplier's word is not enough.
UNPROVEN = (
    "organic",
    "eco-friendly",
    "eco friendly",
    "environment-friendly",
    "environmentally friendly",
    "sustainable",
    "biodegradable",
    "non-toxic",
    "non toxic",
    "nontoxic",
    "chemical-free",
    "smokeless",
    "smoke-free",
    "hypoallergenic",
    "antibacterial",
    "certified",
    "patented",
    "fireproof",
)
_UNPROVEN = re.compile(rf"(?<!\w)({'|'.join(UNPROVEN)})(?!\w)", re.IGNORECASE)


def is_foreign(text: str) -> bool:
    """Whether shoppers would see letters that are not Latin, such as Chinese."""
    return any(char.isalpha() and ord(char) > 0x24F for char in text)


def standard_name(name: str) -> str:
    return _STANDARD.get(name.casefold().strip(), name.strip()[:1].upper() + name.strip()[1:])


def untranslated(listing: Listing) -> list[str]:
    """Words in the listing's facts and options that need a translation."""
    words = []
    for option in listing.options:  # first, because shoppers choose from these
        words += [option.name, *option.values]
    for item in listing.attributes:
        if not _PRIVATE.search(item.name):
            words += [item.name, item.value]
    return list(dict.fromkeys(w for w in words if is_foreign(w) and w not in _STANDARD))


def attributes_of(listing: Listing, translations: Mapping[str, str]) -> list[dict[str, str]]:
    """Facts for shoppers, under standard names. What cannot be read is left out."""
    facts: dict[str, str] = {}
    chosen = {standard_name(translations.get(o.name, o.name)) for o in listing.options}
    # The supplier's own "Material" comes before other names for it, such as "Fabric".
    exact = {a.name.strip().casefold() for a in listing.attributes}
    for item in listing.attributes:
        name = standard_name(translations.get(item.name, item.name))[:60]
        value = _plain(translations.get(item.value, item.value), name in NAMES)
        weaker = name.casefold() in exact and item.name.strip().casefold() != name.casefold()
        private = _PRIVATE.search(item.name) or _PRIVATE.search(name) or _OFFER.search(value)
        known = name in facts or name in chosen
        if not value or is_foreign(name + value) or private or weaker or known:
            continue
        facts[name] = value
    return [{"name": n, "value": v} for n, v in list(facts.items())[:MAX_ATTRIBUTES]]


def for_shoppers(name: str) -> bool:
    """Whether a fact with this name says something about the product itself."""
    return not _PRIVATE.search(name)


def _plain(value: str, important: bool) -> str:
    """The value without unproven claims and empty words. Nothing, if nothing is left."""
    parts = [part.strip() for part in re.split(r"[;,]\s+|[;,](?=[^\d\s])", value)]
    if len(parts) > MOST_PARTS and not important:
        return ""
    kept = []
    for part in parts:
        cleaned = " ".join(_UNPROVEN.sub(" ", part).split())
        emptied = cleaned != part and not re.search(r"[^\W\d_]", cleaned)
        if cleaned and not emptied and cleaned.casefold() not in _NOTHING:
            kept.append(cleaned)
    return value if kept == parts else ", ".join(kept)


# Options and variants

Option = dict[str, Any]  # name, values
Variant = dict[str, Any]  # choices, price_minor


def options_of(
    listing: Listing, translations: Mapping[str, str]
) -> tuple[list[Option], list[Variant]]:
    """Only what the listing says. Each variant has the supplier's price, or None."""
    listing = choosable(listing, translations)
    options: list[Option] = []
    for option in listing.options[:MAX_OPTIONS]:
        name = standard_name(translations.get(option.name, option.name))[:60]
        values = list(dict.fromkeys(translations.get(v, v)[:60] for v in option.values))
        if name.casefold() not in {o["name"].casefold() for o in options}:
            options.append({"name": name, "values": values})
    if not options:
        return [], []
    names = [option["name"] for option in options]
    variants: list[Variant] = []
    if len(options) == len(listing.options):
        for item in listing.variants:
            if len(item.choices) != len(names):
                continue
            chosen = [translations.get(v, v)[:60] for v in item.choices]
            choices = dict(zip(names, chosen, strict=True))
            fits = all(choices[o["name"]] in o["values"] for o in options)
            if fits and choices not in [v["choices"] for v in variants]:
                variants.append({"choices": choices, "price_minor": item.price_minor})
    if not variants:
        options, everything = combine(options)
        return options, [{"choices": c, "price_minor": None} for c in everything]
    variants = variants[:MAX_VARIANTS]
    for offered in options:  # nothing that cannot be ordered
        used = {variant["choices"][offered["name"]] for variant in variants}
        offered["values"] = [value for value in offered["values"] if value in used]
    return options, variants


def choosable(listing: Listing, translations: Mapping[str, str]) -> Listing:
    """The listing without choices like "Contact supplier", and without options of only those."""

    def real(value: str) -> bool:
        words = translations.get(value, value).strip()
        return words.casefold() not in _NOTHING and not (_ASK.search(value) or _ASK.search(words))

    values = [[value for value in option.values if real(value)] for option in listing.options]
    kept = [number for number, left in enumerate(values) if left]
    options = [listing.options[n].model_copy(update={"values": values[n]}) for n in kept]
    variants = [
        variant.model_copy(update={"choices": [variant.choices[n] for n in kept]})
        for variant in listing.variants
        if len(variant.choices) == len(values) and all(real(variant.choices[n]) for n in kept)
    ]
    return listing.model_copy(update={"options": options, "variants": variants})


def combine(options: Sequence[Option]) -> tuple[list[Option], list[dict[str, str]]]:
    """Every combination. Drops the last values of the longest option while there are too many."""
    kept = [{"name": o["name"], "values": list(o["values"])} for o in options]
    while _total(kept) > MAX_VARIANTS:
        max(kept, key=lambda o: (o["name"] != SIZE, len(o["values"])))["values"].pop()
    names = [option["name"] for option in kept]
    every = combinations(*(option["values"] for option in kept))
    return kept, [dict(zip(names, values, strict=True)) for values in every]


def _total(options: Sequence[Option]) -> int:
    total = 1
    for option in options:
        total *= len(option["values"])
    return total


# Sizes

_WORN = re.compile(
    r"\b(t-?shirt|shirt|blouse|top|hoodie|sweater|jumper|cardigan|dress|skirt|jean|trouser|pant|"
    r"legging|short|jacket|coat|suit|blazer|abaya|shoe|sneaker|boot|sandal|heel|loafer|slipper|"
    r"swimsuit|bikini|bra|underwear|pajama|pyjama|uniform)(e?s)?\b|[衣裤鞋裙衫靴]",
    re.IGNORECASE,
)
_LETTERS = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL"]


def is_worn(*texts: str) -> bool:
    """Whether a shopper needs a size to buy it."""
    return any(_WORN.search(text) for text in texts)


def has_size(options: Iterable[Mapping[str, Any]]) -> bool:
    return any(standard_name(option["name"]) == SIZE for option in options)


def read_sizes(answer: str) -> list[str]:
    """Reads "S, M, L", "S to XL", or "38 to 45". An unclear answer gives no sizes."""
    sizes: list[str] = []
    for part in re.split(r"[,;/\n]|\band\b", answer):
        part = part.strip(" .")
        ends = [p.strip().upper() for p in re.split(r"\bto\b|[-\u2013]", part, flags=re.IGNORECASE)]
        if len(ends) == 2 and all(end in _LETTERS for end in ends):
            first, last = (_LETTERS.index(end) for end in ends)
            sizes += _LETTERS[first : last + 1]
        elif len(ends) == 2 and all(re.fullmatch(r"\d{1,3}", end) for end in ends):
            low, high = int(ends[0]), int(ends[1])
            # Clothing in even sizes would be wrong as 8, 9, 10, but the owner sees the result.
            sizes += [str(n) for n in range(low, high + 1)] if high - low < 30 else []
        elif part and len(part) <= 20 and len(part.split()) <= 2:
            sizes.append(part.upper() if part.upper() in _LETTERS else part)
    return list(dict.fromkeys(sizes))[:20]


# Claims. Each may be used only if the listing says it, in English or Chinese.

CLAIMS: dict[str, tuple[str, ...]] = {
    "organic": ("有机",),
    "cotton": ("棉",),
    "linen": ("亚麻", "麻"),
    "silk": ("丝",),
    "wool": ("羊毛",),
    "cashmere": ("羊绒",),
    "leather": ("皮",),
    "bamboo": ("竹",),
    "beeswax": ("蜂蜡",),
    "soy": ("大豆",),
    "gold": ("金",),
    "silver": ("银",),
    "waterproof": ("防水",),
    "recycled": ("再生",),
    "eco-friendly": ("环保", "eco friendly"),
    "sustainable": ("可持续",),
    "biodegradable": ("降解",),
    "handmade": ("手工", "hand-made", "hand made"),
    "hand-poured": ("手工",),
    "vegan": (),
    "natural": ("天然", "自然"),
    "non-toxic": ("无毒",),
    "hypoallergenic": ("抗过敏",),
    "antibacterial": ("抗菌",),
    "certified": ("认证",),
    "patented": ("专利",),
    "fireproof": ("防火",),
    "locally made": (),
    "award-winning": (),
    "best-selling": (),
    "guaranteed": (),
    "warranty": ("保修",),
    "free shipping": (),
    "free delivery": (),
    "discount": (),
}
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _mentions(text: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.IGNORECASE) is not None


def listing_text(listing: Listing) -> str:
    parts = [listing.title]
    # "Handmade: No" must not count as a proof of "handmade".
    said = [a for a in listing.attributes if a.value.strip().casefold() not in _NOTHING]
    parts += [f"{a.name} {a.value}" for a in said]
    parts += [f"{o.name} {' '.join(o.values)}" for o in listing.options]
    return " \n ".join(parts)


def unsupported_claims(text: str, listing: Listing) -> list[str]:
    """Facts in the text that the listing does not contain, or cannot prove."""
    unproven = [claim for claim in UNPROVEN if _mentions(text, claim)]
    # Suppliers add this to real candles too, so it has to be in the title.
    if _mentions(text, "flameless") and not _mentions(listing.title, "flameless"):
        unproven.append("flameless")
    missing = claims_beyond(text, listing_text(listing))
    return unproven + [claim for claim in missing if claim not in unproven]


def claims_beyond(text: str, source: str) -> list[str]:
    claims = [
        claim
        for claim, other in CLAIMS.items()
        if _mentions(text, claim)
        and not _mentions(source, claim)
        and not any(word in source.casefold() for word in other)
    ]
    known = set(_NUMBER.findall(source))
    return claims + [n for n in dict.fromkeys(_NUMBER.findall(text)) if n not in known]


MATERIALS = {
    "acrylic": r"\bacrylic\b|亚克力",
    "bamboo": r"\bbamboo\b|竹",
    "beeswax": r"\bbees?[ -]?wax\b|蜂蜡",
    "coconut wax": r"\bcoconut wax\b|椰子蜡",
    "cotton": r"\bcotton\b|棉",
    "leather": r"(?<!faux )(?<!pu )\bleather\b|真皮",
    "linen": r"\blinen\b|亚麻",
    "nylon": r"\bnylon\b|尼龙|锦纶",
    "palm wax": r"\bpalm wax\b|棕榈蜡",
    "paraffin": r"\bparaf+in\b|石蜡",
    "polyester": r"\bpolyester\b|涤纶|聚酯",
    "silk": r"\bsilk\b|真丝|桑蚕丝",
    "soy": r"\bsoy(bean)?\b|大豆",
    "wool": r"\bwool\b|羊毛",
}
_MADE_OF = re.compile(r"\b(material|fabric|composition|wax)\b|材质|面料|成分", re.IGNORECASE)


def _materials(text: str) -> set[str]:
    return {name for name, words in MATERIALS.items() if re.search(words, text, re.IGNORECASE)}


def materials_note(text: str, listing: Listing) -> str | None:
    """A warning, if the text names a material and the supplier lists others beside it."""
    said = _materials(text)
    listed = _materials(" \n ".join(a.value for a in listing.attributes if _MADE_OF.search(a.name)))
    if not said or listed <= said:
        return None
    return (
        f"The supplier lists several materials: {', '.join(sorted(listed | said))}. "
        "Check what it is really made of before you approve."
    )


def avoided_words(text: str, avoid: Iterable[str]) -> list[str]:
    return [word for word in avoid if _mentions(text, word)]


def avoid_note(words: Iterable[str]) -> str:
    """For the AI that writes, and for the owner if a word stays."""
    listed = ", ".join(f'"{word}"' for word in words)
    return f"Do not use {listed}. The store's brand avoids it."


# Placeholder pictures, listed in storefront/public/products/manifest.json

PLACEHOLDERS = {
    "shoes": r"shoe|sneaker|boot|sandal|heel|loafer|slipper|鞋|靴",
    "bags": r"\bbag|backpack|tote|purse|wallet|suitcase|包",
    "clothing": _WORN.pattern + r"|cloth|fashion|scarf|hijab",
    "home": r"candle|lamp|vase|mug|cup|pillow|blanket|home|kitchen|decor|pot|蜡烛|杯",
    "beauty": r"soap|cream|cosmetic|perfume|beauty|skin|hair|shampoo|makeup",
}


def placeholder_for(*texts: str) -> str:
    for name, pattern in PLACEHOLDERS.items():
        if any(re.search(pattern, text, re.IGNORECASE) for text in texts):
            return name
    return "general"
