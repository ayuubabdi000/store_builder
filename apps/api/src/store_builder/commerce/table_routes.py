"""Bringing in products from a table: first looking, then saving (006, FR-516, FR-517).

Looking saves nothing. Saving sends the same file again, with a mark that names the file, the
products, and the stock that the owner has seen. If one of them changed, nothing is saved.
"""

import asyncio
import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, Response

from store_builder.agents.schemas import Strict
from store_builder.auth.routes import CurrentUser
from store_builder.commerce.lowering import lowest, own_prices, pushed
from store_builder.commerce.products import (
    ACTIVE,
    MOST,
    Content,
    active_products,
    catalog_version,
    check_not_making,
    currency_by_hand,
    fields_of,
    give_slugs,
    new_product,
)
from store_builder.commerce.stock import Pieces, pieces_of
from store_builder.commerce.table import (
    DETAIL,
    EXAMPLE,
    MOST_BYTES,
    OPTION,
    Found,
    Mistake,
    NotATable,
    Table,
    read_table,
    write_table,
    wrong_rows,
)
from store_builder.core.database import (
    Change,
    ConditionFailed,
    DuplicateRecord,
    Insert,
    Record,
    StoreData,
)
from store_builder.core.errors import AppError
from store_builder.sourcing.losses import ask_before_loss, price_changed
from store_builder.trust.checking import check_products
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/products/table", tags=["products"])


class Difference(Strict):
    what: str
    before: str
    after: str


class TableProduct(Strict):
    rows: list[int]
    number: str
    name: str
    category: str
    price_minor: int
    versions: int
    pieces: int | None  # nothing: not counted
    is_new: bool
    differences: list[Difference]  # with the product that is there already


class MistakeView(Strict):
    row: int
    column: str
    text: str


class LookView(Strict):
    mark: str
    currency: str
    room: int  # how many new products still fit
    products: list[TableProduct]
    mistakes: list[MistakeView]
    wrong: str  # the rows with mistakes as a table, or nothing


class Saved(Strict):
    added: int
    changed: int


async def _body(request: Request) -> bytes:
    """The whole file, and never more than is allowed."""
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MOST_BYTES:
            break
    return bytes(data)


def _not_a_table(problem: NotATable) -> AppError:
    return AppError(
        422, "not_a_table", str(problem), "Download the example, and compare it with your table."
    )


def _known(found: Found, products: Sequence[Record]) -> Record | None:
    """By the owner's number, and without one by exactly the same name."""
    if found.number:
        same = (one for one in products if one.get("item_number") == found.number)
        if match := next(same, None):
            return match
    name = found.content.name.casefold()
    return next(
        (
            one for one in products
            if one["name"].casefold() == name and not (found.number and one.get("item_number"))
        ),
        None,
    )  # fmt: skip


def _keep(found: Found, old: Record) -> None:
    """What the table does not say stays as it is."""
    kept: Record = {
        name: old[name]
        for name, column in (
            ("description", "description"),
            ("category", "category"),
            ("availability", "available"),
            ("attributes", "detail"),
        )
        if column not in found.given
    }
    kept["tax_free"] = old.get("tax_free", False)
    found.content = Content.model_validate({**found.content.model_dump(), **kept})


def _match(table: Table, products: Sequence[Record]) -> list[tuple[Found, Record | None]]:
    pairs: list[tuple[Found, Record | None]] = []
    taken: set[UUID] = set()
    for found in table.products:
        old = _known(found, products)
        text = ""
        if old:
            _keep(found, old)
        if old and old["_id"] in taken:
            text = "Another row of this table is the same product."
        elif old and old["options"] and not found.content.options:
            columns = ", ".join(f"“{OPTION} {one['name']}”" for one in old["options"])
            text = f"This product has versions. Add {columns} to your table."
        elif old and (lowered := old.get("lowered")) and lowered["kind"] == "sum":
            if lowered["value"] >= lowest(fields_of(found.content, old)):
                text = "This price is not higher than its discount. End the discount first."
        if text:
            table.mistakes.append(Mistake(found.rows[0], "price" if "price" in text else "", text))
            continue
        if old:
            taken.add(old["_id"])
        pairs.append((found, old))
    kept = {id(found) for found, _ in pairs}
    table.products = [one for one in table.products if id(one) in kept]
    table.mistakes.sort(key=lambda one: one.row)
    return pairs


def _money(minor: int) -> str:
    return f"{minor / 100:.2f}"


def _differences(found: Found, old: Record, pieces: Pieces) -> list[Difference]:
    new = fields_of(found.content, old)
    same: list[tuple[str, str, str]] = [
        ("Name", old["name"], new["name"]),
        ("Description", old["description"], new["description"]),
        ("Category", old["category"], new["category"]),
        ("Availability", old["availability"], new["availability"]),
        ("Details", _facts(old), _facts(new)),
        ("Prices", _prices(old), _prices(new)),
    ]
    for record in _stock(found, new):
        key = (old["_id"], record["variant_id"])
        label = next((_label(v) for v in new["variants"] if v["id"] == record["variant_id"]), "")
        before = pieces.get(key)
        said = "not counted" if before is None else str(before)
        same.append((f"Pieces {label}".strip(), said, str(record["quantity"])))
    return [Difference(what=w, before=b[:300], after=a[:300]) for w, b, a in same if a != b]


def _facts(product: Record) -> str:
    return ", ".join(f"{one['name']}: {one['value']}" for one in product.get("attributes", []))


def _label(variant: Record) -> str:
    return ", ".join(variant["choices"].values())


def _prices(product: Record) -> str:
    if not (variants := product.get("variants")):
        return _money(product["price_minor"])
    return ", ".join(f"{_label(one)} {_money(one['price_minor'])}" for one in variants)


def _stock(found: Found, fields: Record) -> list[Record]:
    """Which version has how many pieces. `fields` are those of the product, with its versions."""
    ids = [(one["choices"], one["id"]) for one in fields["variants"]]
    return [
        {"variant_id": next((i for c, i in ids if c == choices), None), "quantity": quantity}
        for choices, quantity in found.pieces
    ]


def _mark(data: bytes, products: Sequence[Record], pieces: Pieces) -> str:
    counted = sorted(f"{product}:{variant}:{left}" for (product, variant), left in pieces.items())
    seen = "\n".join([hashlib.sha256(data).hexdigest(), catalog_version(products), *counted])
    return hashlib.sha256(seen.encode()).hexdigest()


async def _look(
    store: StoreData, data: bytes
) -> tuple[Table, list[tuple[Found, Record | None]], list[Record], Pieces]:
    try:
        table = await asyncio.to_thread(read_table, data)
    except NotATable as problem:
        raise _not_a_table(problem) from None
    products = await active_products(store)
    pieces = await pieces_of(store, [one["_id"] for one in products])
    return table, _match(table, products), products, pieces


@router.get("")
async def download(workspace: Workspace, example: bool = False) -> Response:
    """The owner's own products as a table, or the example."""
    store = workspace.store
    products = [] if example else await active_products(store)
    pieces = await pieces_of(store, [one["_id"] for one in products]) if products else {}
    text = write_table(_rows(products, pieces) if products else EXAMPLE)
    name = "products.csv" if products else "example.csv"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(text.encode(), media_type="text/csv; charset=utf-8", headers=headers)


def _rows(products: Sequence[Record], pieces: Pieces) -> list[list[object]]:
    def names(part: str) -> list[str]:
        return list(dict.fromkeys(o["name"] for p in products for o in p.get(part, [])))

    options, details = names("options"), names("attributes")
    header = ["number", "name", "description", "category", "price", "pieces", "available"]
    rows: list[list[object]] = [
        [*header, *(f"{OPTION} {one}" for one in options), *(f"{DETAIL} {one}" for one in details)]
    ]
    for product in products:
        facts = {one["name"]: one["value"] for one in product.get("attributes", [])}
        plain: dict[str, Any] = {
            "id": None, "choices": {}, "price_minor": product["price_minor"],
            "availability": product["availability"],
        }  # fmt: skip
        for one in product.get("variants") or [plain]:
            left = pieces.get((product["_id"], one["id"]))
            rows.append(
                [
                    # Without a number of its own, the name leads back to it.
                    product.get("item_number", ""),
                    product["name"],
                    product["description"],
                    product["category"],
                    _money(one["price_minor"]),
                    "" if left is None else left,
                    "yes" if one["availability"] == "available" else "no",
                    *(one["choices"].get(name, "") for name in options),
                    *(facts.get(name, "") for name in details),
                ]
            )
    return rows


@router.post("/look")
async def look(request: Request, workspace: Workspace) -> LookView:
    """Shows what would be saved. Nothing is."""
    store = workspace.store
    currency = await currency_by_hand(store)
    data = await _body(request)
    table, pairs, products, pieces = await _look(store, data)
    shown = []
    for found, old in pairs:
        content = found.content
        differences = _differences(found, old, pieces) if old else []
        shown.append(
            TableProduct(
                rows=found.rows,
                number=found.number,
                name=content.name,
                category=content.category,
                price_minor=content.price_minor,
                versions=len(content.variants),
                pieces=sum(count for _, count in found.pieces) if found.pieces else None,
                is_new=old is None,
                differences=differences,
            )
        )
    return LookView(
        mark=_mark(data, products, pieces),
        currency=currency,
        room=MOST - len(products),
        products=shown,
        mistakes=[MistakeView(row=o.row, column=o.column, text=o.text) for o in table.mistakes],
        wrong=wrong_rows(table) if table.mistakes else "",
    )


@router.post("")
async def save(
    request: Request,
    workspace: Workspace,
    mark: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    known: Literal["change", "leave"],
    user: CurrentUser,
    loss_agreed: Annotated[int | None, Query(ge=1)] = None,
) -> Saved:
    """Saves the right rows. New products are suggestions, which the owner still approves."""
    store, now = workspace.store, datetime.now(UTC)
    await check_not_making(store)
    currency = await currency_by_hand(store)
    data = await _body(request)
    _, pairs, products, pieces = await _look(store, data)
    if _mark(data, products, pieces) != mark:
        raise _changed()
    fresh = [found for found, old in pairs if old is None]
    if len(products) + len(fresh) > MOST:
        raise AppError(
            409,
            "too_many_products",
            f"A store can have at most {MOST} products.",
            f"This table has {len(fresh)} new ones, and {MOST - len(products)} still fit.",
            work_saved=True,
        )
    position = max((one["position"] for one in products), default=0)
    records, stock, changes = [], [], []
    for number, found in enumerate(fresh, start=1):
        more = {"item_number": found.number} if found.number else {}
        record = new_product(uuid4(), found.content, currency, position + number, **more)
        records.append(record)
        stock += [{"product_id": record["_id"], **one} for one in _stock(found, record)]
    updates = [(f, o) for f, o in pairs if o and known == "change" and _differs(f, o, pieces)]
    # What new products cost is not known yet. They are asked about before they are approved.
    news = [{**old, **fields_of(found.content, old)} for found, old in updates]
    repriced = [new for new, (_, old) in zip(news, updates, strict=True) if price_changed(old, new)]
    await ask_before_loss(store, repriced, helper=workspace.helper, agreed=loss_agreed)
    for found, old in updates:
        change, counted = _update(found, old, currency, pieces, now, user.id)
        changes += change
        stock += counted
    if records:
        await give_slugs(store, records)
    try:
        await store.save_together(
            *changes,
            Insert("products", records),
            Insert("stock", [{"_id": uuid4(), **one, "updated_at": now} for one in stock]),
        )
    except (ConditionFailed, DuplicateRecord):
        raise _changed() from None
    await check_products(store)
    return Saved(added=len(records), changed=len(updates))


def _differs(found: Found, old: Record, pieces: Pieces) -> bool:
    number = bool(found.number) and old.get("item_number") != found.number
    return number or bool(_differences(found, old, pieces))


def _update(
    found: Found, old: Record, currency: str, pieces: Pieces, now: datetime, user_id: UUID
) -> tuple[list[Change], list[Record]]:
    """The changes of one product, and pieces that were not counted before."""
    fields = fields_of(found.content, old)
    if found.number:
        fields["item_number"] = found.number
    update: Record = {
        "$set": {
            **fields,
            "currency": currency,
            "needs": [] if fields["options"] else old["needs"],
            "notes": [],
            "revision": old["revision"] + 1,
            "updated_at": now,
            "changed": {"user_id": user_id, "at": now},
        }
    }
    if own_prices(fields) != own_prices(old):
        update["$push"] = pushed(old, now)
    same = {"_id": old["_id"], "revision": old["revision"], **ACTIVE}
    changes, counted = [Change("products", same, update, required=True)], []
    for one in _stock(found, fields):
        before = pieces.get((old["_id"], one["variant_id"]))
        record = {"product_id": old["_id"], "variant_id": one["variant_id"]}
        if before is None:
            counted.append({**record, "quantity": one["quantity"]})
        elif before != one["quantity"]:
            # An order may take a piece in this moment. Then the owner looks again.
            new = {"$set": {"quantity": one["quantity"], "updated_at": now}}
            changes.append(Change("stock", {**record, "quantity": before}, new, required=True))
    return changes, counted


def _changed() -> AppError:
    return AppError(
        409,
        "changed",
        "Your products or your file changed in the meantime.",
        "Look at the table again, then save it.",
        work_saved=True,
    )
