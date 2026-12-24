"""Searches Alibaba and 1688 through API.SH (https://api.sh/alibaba-api, https://api.sh/1688-api).

Written from its published documentation, and checked against live answers on 2026-12-23 (T114).
"""

import re
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from store_builder.marketplace.base import (
    CURRENCY,
    Candidate,
    Listing,
    Marketplace,
    SearchPhoto,
    SearchRefused,
    SearchUnavailable,
    to_minor,
)

ADDRESS = "https://api.api.sh"
TIMEOUT = 120.0  # what their documentation recommends
PHOTO_HOST = ".alicdn.com"
LISTING_HOSTS = (".alibaba.com", ".1688.com")

Json = dict[str, Any]


class ApishSearch:
    name = "apish"

    def __init__(
        self, token: str, url: str = "", transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        url = url or ADDRESS
        if not url.startswith("https://"):
            raise ValueError("MARKETPLACE_URL must start with https://")
        if not token:
            raise ValueError("MARKETPLACE_TOKEN is missing")
        self._client = httpx.AsyncClient(
            base_url=url,
            headers={"x-api-key": token},
            transport=transport,
            timeout=TIMEOUT,
            follow_redirects=False,  # the key must not follow to another address
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, **query: str | int | None) -> Json:
        """Returns an empty answer if the service found nothing."""
        sent = {key: value for key, value in query.items() if value is not None}
        try:
            response = await self._client.get(path, params=sent)
        except httpx.HTTPError as exc:
            raise SearchUnavailable(type(exc).__name__) from exc
        status = response.status_code
        if status in (401, 403):
            raise SearchRefused("search_access")
        if status == 402:
            raise SearchRefused("search_credits")
        if status in (400, 404):
            return {}
        if status != 200:
            raise SearchUnavailable(f"status {status}")
        try:
            answer = response.json()
        except ValueError as exc:
            raise SearchUnavailable("the service sent an unknown answer") from exc
        if not isinstance(answer, dict):
            raise SearchUnavailable("the service sent an unknown answer")
        return answer

    async def search_text(
        self, marketplace: Marketplace, words: str, max_quantity: int | None
    ) -> list[Candidate]:
        if marketplace == "alibaba":
            answer = await self._get("/alibaba/v1/search", q=words, max_moq=max_quantity)
            return _read_all(answer.get("products"), _alibaba_result)
        # 1688 has no filter for the smallest order. Its details show it.
        answer = await self._get("/1688/v1/search", q=words)
        return _read_all(answer.get("items"), _1688_result)

    async def search_image(
        self, marketplace: Marketplace, photo: SearchPhoto, max_quantity: int | None
    ) -> list[Candidate] | None:
        if marketplace != "alibaba":
            return None
        answer = await self._get("/alibaba/v1/image-search", url=photo.link, max_moq=max_quantity)
        return _read_all(answer.get("products"), _alibaba_result)

    async def get_details(self, marketplace: Marketplace, listing_id: str) -> Listing | None:
        if marketplace == "alibaba":
            answer = await self._get("/alibaba/v1/product", id=listing_id)
            read = _alibaba_listing
        else:
            answer = await self._get("/1688/v1/product", offer_id=listing_id)
            read = _1688_listing
        try:
            return Listing.model_validate(read(answer)) if answer else None
        except ValidationError:
            return None


def _read_all(items: Any, read: Any) -> list[Candidate]:
    """One unusable result does not spoil the others."""
    found = []
    for item in _dicts(items):
        try:
            found.append(Candidate.model_validate(read(item)))
        except ValidationError:
            continue
    return found


def _dicts(value: Any) -> list[Json]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _dict(value: Any) -> Json:
    return value if isinstance(value, dict) else {}


def _address(value: Any, hosts: tuple[str, ...]) -> str | None:
    if not isinstance(value, str) or len(value) > 1000:
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    safe = parts.scheme == "https" and f".{parts.hostname or ''}".endswith(hosts)
    return value if safe else None


def _photo(*values: Any) -> str | None:
    return next((a for v in values if (a := _address(v, (PHOTO_HOST,)))), None)


def _first(value: Any) -> Any:
    return value[0] if isinstance(value, list) and value else None


def _quantity(value: Any) -> int | None:
    if isinstance(value, str):  # "20 pieces"
        digits = re.match(r"\s*([\d,]+)", value)
        value = int(digits[1].replace(",", "") or 0) if digits else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _smallest_order_price(tiers: Any, otherwise: Any) -> int | None:
    """The price for the smallest order, which is the highest one."""
    known = [
        t for t in _dicts(tiers) if _quantity(t.get("min_quantity")) and to_minor(t.get("price"))
    ]
    if not known:
        return to_minor(otherwise)
    least = min(t["min_quantity"] for t in known)
    return max(to_minor(t["price"]) or 0 for t in known if t["min_quantity"] == least)


def _alibaba_result(item: Json) -> Json:
    highest = item.get("price_max") or item.get("price_min")
    return {
        "marketplace": "alibaba",
        "listing_id": str(item.get("id")),
        "title": item.get("title"),
        "price_minor": _smallest_order_price(item.get("quantity_prices"), highest),
        "currency": item.get("currency") or CURRENCY["alibaba"],
        "min_quantity": _quantity(item.get("min_order")),
        "supplier_name": _dict(item.get("supplier")).get("name"),
        "url": _address(item.get("url"), LISTING_HOSTS),
        "photo_url": _photo(item.get("image")),
    }


def _1688_result(item: Json) -> Json:
    return {
        "marketplace": "1688",
        "listing_id": str(item.get("offer_id")),
        "title": item.get("title"),
        "price_minor": to_minor(item.get("price")),
        "currency": item.get("currency") or CURRENCY["1688"],
        "supplier_name": _dict(item.get("shop")).get("name"),
        "url": _address(item.get("url"), LISTING_HOSTS),
        "photo_url": _photo(item.get("image")),
    }


def _attributes(items: Any) -> list[Json]:
    return [
        {"name": item["name"], "value": str(item["value"])}
        for item in _dicts(items)
        if isinstance(item.get("name"), str)
        and item["name"].strip()
        and str(item.get("value") or "").strip()
    ][:60]


def _options(items: Any) -> list[Json]:
    options = []
    for item in _dicts(items):
        values = [v["name"] for v in _dicts(item.get("values")) if v.get("name")]
        if isinstance(item.get("name"), str) and item["name"].strip() and values:
            options.append({"name": item["name"], "values": values})
    return options


def _variants(items: Any, choices: str) -> list[Json]:
    return [
        {"choices": item[choices], "price_minor": to_minor(item.get("price"))}
        for item in _dicts(items)
        if isinstance(item.get(choices), list)
        and all(isinstance(choice, str) and choice.strip() for choice in item[choices])
    ]


def _alibaba_listing(item: Json) -> Json:
    price = _dict(item.get("price"))
    return {
        "marketplace": "alibaba",
        "listing_id": str(item.get("id")),
        "title": item.get("title"),
        "price_minor": _smallest_order_price(price.get("tiers"), None),
        "currency": price.get("currency") or CURRENCY["alibaba"],
        "min_quantity": _quantity(_dict(item.get("min_order")).get("quantity")),
        "supplier_name": _dict(item.get("supplier")).get("name"),
        "url": _address(item.get("url"), LISTING_HOSTS),
        "photo_url": _photo(_first(item.get("images"))),
        "attributes": _attributes(item.get("attributes") or item.get("key_attributes")),
        "options": _options(item.get("options")),
        "variants": _variants(item.get("skus"), "options"),
    }


def _1688_facts(item: Json) -> Any:
    """Where live answers have the facts while their own "attributes" is empty."""
    facts = _dict(_dict(_dict(item.get("raw")).get("data")).get("productAttributes"))
    return _dict(facts.get("fields")).get("data")


def _1688_listing(item: Json) -> Json:
    shop = _dict(item.get("shop"))
    return {
        "marketplace": "1688",
        "listing_id": str(item.get("offer_id")),
        "title": item.get("title"),
        "price_minor": _smallest_order_price(item.get("price_range"), None),
        "currency": item.get("currency") or CURRENCY["1688"],
        "min_quantity": _quantity(item.get("min_order_quantity")),
        "supplier_name": shop.get("company"),
        "url": _address(item.get("url"), LISTING_HOSTS),
        "photo_url": _photo(_first(item.get("images"))),
        "attributes": _attributes(item.get("attributes") or _1688_facts(item)),
        "options": _options(item.get("sku_props")),
        "variants": _variants(item.get("skus"), "attributes"),
    }
