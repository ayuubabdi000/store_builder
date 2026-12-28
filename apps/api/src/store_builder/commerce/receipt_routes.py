"""The owner's receipts: a month of them, and all of it as one file (006, FR-512)."""

import asyncio
import csv
import html
import io
import zipfile
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import Field

from store_builder.agents.schemas import Strict
from store_builder.commerce.receipts import ReceiptView, view
from store_builder.core.database import Record, StoreData
from store_builder.core.errors import AppError
from store_builder.shopping.links import address_of
from store_builder.shopping.receipt import STYLE, day_of, paper, percent
from store_builder.workspaces.access import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/receipts", tags=["receipts"])
MOST = 10_000  # in a month
Month = Annotated[str, Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")]
COLUMNS = (
    "number", "kind", "belongs_to", "date", "order", "company", "company_tax_number", "currency",
    "products", "discount", "delivery", "total", "tax_rate", "tax", "without_tax", "paid_with",
)  # fmt: skip


class Receipts(Strict):
    month: str
    months: list[str]  # that have any, the newest first
    currency: str
    total_minor: int  # what came, without what went back
    tax_minor: int
    receipts: list[ReceiptView]


class WhichMonth(Strict):
    month: Month


async def _of(store: StoreData, month: str) -> list[Record]:
    """In universal time, like the day that is printed on each of them."""
    first = datetime.strptime(month, "%Y-%m").replace(tzinfo=UTC)
    after = first.replace(year=first.year + first.month // 12, month=first.month % 12 + 1)
    when = {"at": {"$gte": first, "$lt": after}}
    return await store.find("receipts", when, sort=[("number", 1)], limit=MOST)


def _sum(found: list[Record], kind: str, part: str = "") -> int:
    papers = [one for one in found if one["kind"] == kind]
    if part:
        return sum(int(tax[part]) for one in papers for tax in one["taxes"])
    return sum(int(one["total_minor"]) for one in papers)


@router.get("")
async def read(workspace: Workspace, request: Request, month: Month) -> Receipts:
    store = workspace.store
    found = await _of(store, month)
    per_month = {"_id": {"$dateToString": {"date": "$at", "format": "%Y-%m"}}}
    months = await store.aggregate("receipts", [{"$group": per_month}, {"$sort": {"_id": -1}}])
    name = (await store.about()).get("public_name") or ""

    def address(one: Record) -> str:
        base = address_of(request.app.state.settings, name, store.store_id, one["order_id"])
        return f"{base}/receipt/{one['number']}"

    return Receipts(
        month=month,
        months=[one["_id"] for one in months],
        currency=found[0]["currency"] if found else "USD",
        total_minor=_sum(found, "paid") - _sum(found, "back"),
        tax_minor=_sum(found, "paid", "tax_minor") - _sum(found, "back", "tax_minor"),
        receipts=[view(one, address(one)) for one in found],
    )


@router.post("/download")
async def download(body: WhichMonth, workspace: Workspace) -> Response:
    """All papers on one page for printing, and one table with the sums."""
    found = await _of(workspace.store, body.month)
    if not found:
        raise AppError(
            409, "nothing_there", "There are no receipts in this month.", "Choose another month.",
            work_saved=True,
        )  # fmt: skip
    file = await asyncio.to_thread(_file, found, body.month)
    name = f"receipts-{body.month}.zip"
    return Response(
        file, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )  # fmt: skip


def _file(found: list[Record], month: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("receipts.csv", _table(found))
        archive.writestr("receipts.html", _papers(found, month))
    return out.getvalue()


def _papers(found: list[Record], month: str) -> str:
    title = html.escape(f"Receipts {month}")
    look = "body{font:1rem/1.6 system-ui,sans-serif;color:#26302c;max-width:40rem;margin:2rem auto}"
    papers = "".join(paper(one, "en") for one in found)
    return (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title>'
        f"<style>{look}dl div{{display:flex;justify-content:space-between;gap:1rem}}dd{{margin:0}}"
        f".paper{{margin-bottom:2rem}}</style>{STYLE}<h1 class=no-print>{title}</h1>{papers}</html>"
    )


def _cell(value: object) -> object:
    """A text that a table program would take for a calculation is only a text."""
    text = str(value)
    return f"'{text}" if isinstance(value, str) and text[:1] in "=+-@\t\r" and text else value


def _table(found: list[Record]) -> str:
    """Money that went back is below zero, so that a sum of a column is right."""
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(COLUMNS)
    for one in found:
        sign = -1 if one["kind"] == "back" else 1

        def money(minor: int, sign: int = sign) -> str:
            return f"{sign * minor / 100:.2f}"

        taxed = [tax for tax in one["taxes"] if tax["rate"]]
        company = one.get("company") or {}
        cells = [
            _cell(cell) for cell in (
                one["number"], one["kind"], one.get("of", ""), day_of(one["at"]),
                one["order_number"], company.get("name", ""), company.get("number", ""),
                one["currency"],
            )
        ]  # fmt: skip
        numbers = [
            money(sum(line["total_minor"] for line in one["lines"])),
            money(one["discount_minor"]), money(one["delivery_minor"]), money(one["total_minor"]),
            percent(taxed[0]["rate"]) if taxed else "",
            money(sum(tax["tax_minor"] for tax in taxed)),
            money(sum(tax["amount_minor"] for tax in one["taxes"] if not tax["rate"])),
        ]  # fmt: skip
        writer.writerow([*cells, *numbers, _cell(one["paid_with"] or "cash")])
    return "\ufeff" + text.getvalue()  # the mark lets table programs read all letters
