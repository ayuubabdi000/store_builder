"""Everything that belongs to one person, in one file (FR-312)."""

import asyncio
import csv
import html
import io
import json
import zipfile
from collections.abc import Callable
from datetime import datetime
from tempfile import SpooledTemporaryFile
from typing import IO, Any
from uuid import UUID

from store_builder.commerce.products import slug_of
from store_builder.commerce.stock import pieces_of
from store_builder.core.database import Record, StoreData

IN_MEMORY = 10 * 1024 * 1024  # what is larger goes to the disk
PAGE = 500
# One at a time, because pictures need memory.
_making = asyncio.Semaphore(1)
_INTERNAL = {"_id", "store_id", "job_id", "data", "token_hash", "user_id"}
STYLE = """body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #bbb;padding:.4rem;text-align:left;
vertical-align:top}img{max-width:12rem;margin:.25rem}h2{margin-top:3rem}"""


async def make_file(
    user: Record, workspaces: list[Record], open_store: Callable[[Record], StoreData]
) -> IO[bytes]:
    async with _making:
        file = SpooledTemporaryFile(max_size=IN_MEMORY)
        try:
            with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
                used: set[str] = set()
                stores = []
                for workspace in sorted(workspaces, key=lambda one: one["created_at"]):
                    folder = _folder(workspace["name"], used)
                    stores.append(await _store(archive, folder, workspace, open_store(workspace)))
                # Since when the second step is on, and never what its codes are made of.
                since = (user.get("second_step") or {}).get("on_since")
                account = _plain({**user, "second_step": since} if since else _without(user))
                everything = {"account": account, "stores": stores}
                archive.writestr("data.json", json.dumps(everything, indent=2, ensure_ascii=False))
                archive.writestr("index.html", _page(account, stores))
        except BaseException:
            file.close()
            raise
        file.seek(0)
        return file


def _without(user: Record) -> Record:
    return {name: value for name, value in user.items() if name != "second_step"}


def _folder(name: str, used: set[str]) -> str:
    plain = slug_of(name)[:40]
    folder, number = plain, 1
    while folder in used:
        number += 1
        folder = f"{plain}-{number}"
    used.add(folder)
    return folder


async def _store(
    archive: zipfile.ZipFile, folder: str, workspace: Record, store: StoreData
) -> Record:
    brief = await store.find_one("briefs", {}) or {}
    brands = await store.find("brand_profiles", {}, sort=[("revision", -1)], limit=1)
    live = await store.find_one("deployments", {"status": "live"})
    sources = {one["product_id"]: one for one in await _all(store, "product_sources")}
    costs = {one["product_id"]: one for one in await _all(store, "product_costs")}
    pieces = await pieces_of(store)
    products = [
        {
            **_plain(one),
            "price": _money(one["price_minor"]),
            "supplier": _plain(sources.get(one["_id"])),
            "own_costs": _plain(costs.get(one["_id"])),
            "pieces": [
                {"version": label, "pieces": pieces[one["_id"], variant]}
                for variant, label in _versions(one)
                if (one["_id"], variant) in pieces
            ],
        }
        for one in await _all(store, "products")
    ]
    orders = [_order(one) for one in await _all(store, "orders", "number")]
    requests = [
        {"request": one["request"], "status": one["status"], "date": _plain(one["created_at"])}
        for one in await _all(store, "change_requests")
    ]
    pictures = await _pictures(archive, folder, store)
    archive.writestr(
        f"{folder}/products.csv",
        _table(products, ("name", "description", "category", "price", "currency", "status")),
    )
    rows = [
        {**order, **item, "currency": order["currency"]}
        for order in orders
        for item in order["items"]
    ]
    columns = (
        "number", "date", "is_test", "state", "step", "customer_name", "customer_email",
        "customer_phone", "customer_address", "payment_number", "product", "version",
    )  # fmt: skip
    archive.writestr(
        f"{folder}/orders.csv", _table(rows, (*columns, "quantity", "sum", "currency"))
    )
    return {
        "name": workspace["name"],
        "folder": folder,
        "created_at": _plain(workspace["created_at"]),
        "address": live["url"] if live else None,
        "contact": _plain(workspace["store"].get("contact")),
        "payment_and_delivery": _plain(await store.find_one("selling", {})),
        "shipping_and_customs": _plain(await store.find_one("sourcing", {})),
        "products_from_photos": [
            {**_plain(one), "price": _money(one["price_minor"]) if "price_minor" in one else None}
            for one in await _all(store, "photo_drafts")
        ],
        "changes_at_suppliers": [_plain(one) for one in await _all(store, "source_changes")],
        "brief": _plain(brief),
        "brand": _plain(brands[0]) if brands else None,
        "products": products,
        "orders": orders,
        "change_requests": requests,
        "receipts": [
            {name: _plain(value) for name, value in one.items() if name not in _INSIDE}
            for one in await store.find("receipts", {}, sort=[("number", 1)], limit=100_000)
        ],
        "product_reviews": [
            {name: _plain(value) for name, value in one.items() if name not in _INSIDE}
            for one in await store.find("product_reviews", {}, sort=[("at", 1)], limit=100_000)
        ],
        "helpers": [
            {name: _plain(value) for name, value in one.items() if name in _HELPER}
            for one in await store.find("helpers", {}, limit=1000)
        ],
        "visitors": [
            {name: _plain(value) for name, value in one.items() if name not in _INSIDE}
            for one in await store.find("visit_days", {}, sort=[("day", 1)], limit=100)
        ],
        "emails_wanted": [
            {name: one[name] for name in ("orders", "stock", "week")}
            for one in await _all(store, "mail_choices")
        ],
        "newsletters": [_plain(one) for one in await _all(store, "newsletters")],
        "newsletter_readers": [
            {name: _plain(one.get(name)) for name in ("email", "state", "asked_at", "agreed_at")}
            for one in await _all(store, "readers")
        ],
        "web_address": _plain((workspace["store"].get("domain") or {}).get("address")),
        "questions_about_rules": [
            {k: _plain(one.get(k)) for k in ("state", "objection", "answer", "at", "decided_at")}
            for one in await store.rules.of_store(store.store_id)
        ],
        "pictures": pictures,
    }


def _versions(product: Record) -> list[tuple[UUID | None, str]]:
    versions = [
        (one["id"], ", ".join(one["choices"].values())) for one in product.get("variants", [])
    ]
    return [*versions] or [(None, "")]


async def _all(store: StoreData, collection: str, key: str = "_id") -> list[Record]:
    """Every record, however many there are."""
    found: list[Record] = []
    while True:
        after = {key: {"$gt": found[-1][key]}} if found else {}
        page = await store.find(collection, after, sort=[(key, 1)], limit=PAGE)
        found += page
        if len(page) < PAGE:
            return found


async def _pictures(archive: zipfile.ZipFile, folder: str, store: StoreData) -> list[Record]:
    listed = await store.aggregate(
        "store_images",
        [
            {"$match": {"data": {"$exists": True}}},
            {"$sort": {"created_at": 1, "_id": 1}},
            {"$project": {"alt": 1, "kind": 1}},
        ],
    )
    pictures = []
    for number, one in enumerate(listed, 1):
        image = await store.find_one("store_images", {"_id": one["_id"]})
        if image is None or "data" not in image:
            continue  # discarded a moment ago
        name = f"{folder}/pictures/{number}-{one['kind']}.webp"
        await asyncio.to_thread(archive.writestr, name, bytes(image["data"]))
        pictures.append({"file": name, "shows": one["alt"]})
    return pictures


_INSIDE = ("_id", "store_id", "order_id")
_HELPER = ("email", "orders", "products", "state", "invited_at", "joined_at")
# What only a real order has.
_REAL_ORDER = ("step", "steps", "customer_phone", "customer_address", "language", "delivery",
               "payment", "goods_minor", "pay_until", "ended_at", "requests", "answer",
               "return_days", "company", "tax_rate", "discount")  # fmt: skip


def _order(order: Record) -> Record:
    return {
        "number": order["number"],
        "date": _plain(order["created_at"]),
        "state": order.get("state", "new"),
        "customer_name": order["customer_name"],
        "customer_email": order["customer_email"],
        "is_test": order["is_test"],
        **{key: _plain(order[key]) for key in _REAL_ORDER if key in order},
        "payment_number": order.get("payment", {}).get("reference"),
        "currency": order["currency"],
        "total": _money(order["total_minor"]),
        "items": [
            {
                "product": item["product_name"],
                "version": item["variant_label"],
                "quantity": item["quantity"],
                "sum": _money(item["line_total_minor"]),
            }
            for item in order["items"]
        ],
    }


def _money(minor: int) -> str:
    return f"{minor / 100:.2f}"


def _plain(value: Any) -> Any:
    """What JSON can hold, without the parts that only the program needs."""
    if isinstance(value, dict):
        return {key: _plain(one) for key, one in value.items() if key not in _INTERNAL}
    if isinstance(value, list):
        return [_plain(one) for one in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value if value is None or isinstance(value, str | int | float | bool) else str(value)


def _cell(value: Any) -> str:
    """A text that begins like a formula must stay a text when a table program opens it."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _table(rows: list[Record], columns: tuple[str, ...]) -> str:
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(columns)
    writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)
    return "\ufeff" + text.getvalue()  # the mark lets table programs read all letters


def _page(account: Record, stores: list[Record]) -> str:
    e = html.escape
    parts = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width"><title>Your data</title>',
        f"<style>{STYLE}</style><h1>Your data in Store Builder</h1>",
        f"<p>Account: {e(account['email'])}, since {e(account['created_at'][:10])}</p>",
        "<p>The same data for programs is in <code>data.json</code>.</p>",
    ]
    if account["credits"]["changes"]:
        parts.append(f"<h2>Credits</h2><p>{account['credits']['left']} are left.</p><table>")
        parts.append("<tr><th>Day</th><th>What</th><th>How many</th><th>Left</th></tr>")
        for one in account["credits"]["changes"]:
            about = ", ".join(str(one[k]) for k in ("what", "work", "store", "why") if k in one)
            row = (one["at"][:10], about, str(one["amount"]), str(one["after"]))
            parts.append("<tr>" + "".join(f"<td>{e(text)}</td>" for text in row) + "</tr>")
        parts.append("</table>")
    for store in stores:
        parts.append(f"<h2>{e(store['name'])}</h2>")
        if store["address"]:
            parts.append(f"<p>Address: {e(store['address'])}</p>")
        for title, record in (
            ("Contact", store["contact"]),
            ("Brief", store["brief"]),
            ("Brand", store["brand"]),
        ):
            parts.append(f"<h3>{title}</h3><table>")
            for key, value in (record or {}).items():
                if value not in (None, "", [], {}):
                    shown = value if isinstance(value, str) else json.dumps(value, indent=1)
                    parts.append(f"<tr><th>{e(key)}</th><td>{e(str(shown))}</td></tr>")
            parts.append("</table>")
        parts.append("<h3>Products</h3><table><tr><th>Name</th><th>Text</th><th>Price</th></tr>")
        for one in store["products"]:
            price = e(f"{one['price']} {one['currency']}")
            parts.append(
                f"<tr><td>{e(one['name'])}</td><td>{e(one['description'])}</td><td>{price}</td></tr>"
            )
        parts.append("</table><h3>Orders</h3><table>")
        parts.append("<tr><th>Number</th><th>Shopper</th><th>Products</th><th>Total</th></tr>")
        for one in store["orders"]:
            named = ("customer_name", "customer_email", "customer_phone", "customer_address")
            who = " ".join(filter(None, (one.get(name) for name in named)))
            what = ", ".join(f"{i['quantity']} x {i['product']}" for i in one["items"])
            total = e(f"{one['total']} {one['currency']}")
            number = f"{one['number']} (test)" if one["is_test"] else str(one["number"])
            cells = "".join(f"<td>{cell}</td>" for cell in (number, e(who), e(what), total))
            parts.append(f"<tr>{cells}</tr>")
        parts.append("</table><h3>Pictures</h3><p>")
        for one in store["pictures"]:
            parts.append(f'<img src="{e(one["file"])}" alt="{e(one["shows"])}">')
        parts.append("</p>")
    return "\n".join([*parts, "</html>"])
