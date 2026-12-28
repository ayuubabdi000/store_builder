"""Reads products from a table that an owner has saved as CSV (006, FR-516, FR-517).

Nothing here saves anything. Every cell is only a text: a formula stays the letters that it is.
"""

import csv
import io
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from store_builder.commerce.products import Content
from store_builder.commerce.stock import MOST_PIECES
from store_builder.marketplace.catalog import MAX_OPTIONS, MAX_VARIANTS
from store_builder.workspaces.text import clean_line, clean_text

MOST_BYTES = 1_000_000
MOST_ROWS = 500
COLUMNS = ("number", "name", "description", "category", "price", "pieces", "available")
NEEDED = ("name", "price")
OPTION, DETAIL = "option:", "detail:"
YES, NO = ("", "yes", "y", "true", "1", "haa"), ("no", "n", "false", "0", "maya")
MARK = "'"  # before a text that a table program would take for a formula
FORMULA = ("=", "+", "-", "@")

EXAMPLE = [
    ["number", "name", "description", "category", "price", "pieces", "available", "option: Size",
     "detail: Material"],
    ["C-1", "Morning candle", "Burns for 40 hours.", "Candles", "12.50", "20", "yes", "",
     "Beeswax"],
    ["T-1", "Linen shirt", "Light, for warm days.", "Shirts", "18", "5", "yes", "Small", "Linen"],
    ["T-1", "Linen shirt", "", "", "18", "8", "yes", "Medium", ""],
    ["T-1", "Linen shirt", "", "", "20", "0", "yes", "Large", ""],
]  # fmt: skip


class NotATable(Exception):
    """The text says what is wrong with the whole file."""


@dataclass(frozen=True)
class Mistake:
    row: int  # as the table program counts, with the names of the columns in row 1
    column: str
    text: str


@dataclass
class Found:
    """One product, as it would be."""

    rows: list[int]
    number: str
    content: Content
    pieces: list[tuple[dict[str, str], int]]  # for the versions that are counted
    # The columns in which something is written. The others change nothing in a known product.
    given: frozenset[str] = frozenset()


@dataclass
class Table:
    header: list[str]
    rows: list[int]
    lines: list[list[str]]  # as they are in the file, for giving the wrong ones back
    products: list[Found] = field(default_factory=list)
    mistakes: list[Mistake] = field(default_factory=list)


def _decode(data: bytes) -> str:
    if data[:2] == b"PK" or data[:4] == b"\xd0\xcf\x11\xe0":
        raise NotATable("This is a file of a table program. Save it there as CSV, and choose that.")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data:
        raise NotATable("This is not a table. Save your table as CSV, and choose that file.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")  # older programs


def _delimiter(text: str) -> str:
    """The sign that is most often in the first line, outside of quotes."""
    first = re.sub(r'"[^"]*"', "", text.lstrip("\r\n").partition("\n")[0])
    return max(",;\t", key=first.count)


def _rows(data: bytes) -> list[tuple[int, list[str]]]:
    if len(data) > MOST_BYTES:
        raise NotATable("This file is too large. At most 1 megabyte is possible.")
    text = _decode(data)
    found = []
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=_delimiter(text))
    try:
        for number, cells in enumerate(reader, start=1):
            if any(cell.strip() for cell in cells):
                found.append((number, [cell.strip() for cell in cells]))
            if len(found) > MOST_ROWS + 1:
                raise NotATable(f"This table has too many rows. At most {MOST_ROWS} are possible.")
    except csv.Error:
        raise NotATable("This table cannot be read. Save it again as CSV.") from None
    if len(found) < 2:
        raise NotATable("There are no products in this file. The first row names the columns.")
    return found


def _plain(cell: str) -> str:
    """Without the mark that our own tables put before a formula."""
    return cell[1:] if cell[:1] == MARK and cell[1:2] in FORMULA else cell


def read_price(text: str) -> int | None:
    """In the smallest unit. "12.50", "12,50", "1,200", "1.200,50", and "$12" are all known."""
    plain = re.sub(r"[^\d.,-]", "", text)
    if not re.search(r"\d", plain) or "-" in plain:
        return None
    whole, cents = plain, ""
    if part := re.fullmatch(r"(.*)([.,])(\d{1,2})", plain):
        whole, cents = part[1], part[3]
        if part[2] in whole:
            return None  # one sign cannot mean two things
    if not re.fullmatch(r"\d+|\d{1,3}(,\d{3})+|\d{1,3}(\.\d{3})+", whole):
        return None
    return int(re.sub(r"\D", "", whole)) * 100 + int(cents.ljust(2, "0") or 0)


def _columns(header: Sequence[str]) -> list[str]:
    """The name of each column as we know it: plain, or beginning with "option:" or "detail:"."""
    names = []
    for cell in header:
        name = clean_line(cell)
        low = name.casefold()
        for kind in (OPTION, DETAIL):
            if low.startswith(kind[:-1]) and ":" in name:
                name = kind + clean_line(name.partition(":")[2])
                break
        else:
            name = low
        known = name in COLUMNS or (name.startswith((OPTION, DETAIL)) and not name.endswith(":"))
        if name and not known:
            raise NotATable(
                f"The column “{clean_line(cell)[:60]}” is not known. Use the names of the example."
            )
        if name and name in names:
            raise NotATable(f"The column “{clean_line(cell)[:60]}” is there twice.")
        names.append(name)
    if missing := [one for one in NEEDED if one not in names]:
        raise NotATable(f"The column “{missing[0]}” is missing. The first row names the columns.")
    return names


def _group(rows: Sequence[tuple[int, Mapping[str, str]]]) -> list[list[tuple[int, Any]]]:
    """Rows with the same number belong together, and without a number those with one name."""
    groups: dict[tuple[str, str], list[tuple[int, Any]]] = {}
    for row, cells in rows:
        number, name = cells.get("number", ""), cells.get("name", "")
        key = ("number", number) if number else ("name", name.casefold() or f"row {row}")
        groups.setdefault(key, []).append((row, cells))
    return list(groups.values())


def read_table(data: bytes) -> Table:
    (_, header), *lines = _rows(data)
    names = _columns(header)
    table = Table(header, [row for row, _ in lines], [cells for _, cells in lines])
    rows = []
    for number, cells in lines:
        if len(cells) > len(names) and any(cells[len(names) :]):
            table.mistakes.append(
                Mistake(number, "", "This row has more cells than the first one.")
            )
            continue
        filled = zip(names, [*cells, *[""] * len(names)], strict=False)
        rows.append((number, {name: _plain(cell) for name, cell in filled if name}))
    for group in _group(rows):
        product = _product(group, table.mistakes)
        if product:
            table.products.append(product)
    table.mistakes.sort(key=lambda one: one.row)
    return table


def _product(group: list[tuple[int, Any]], mistakes: list[Mistake]) -> Found | None:
    """A product with one mistake is left out as a whole, so that no half of it is saved."""
    before = len(mistakes)
    first_row, first = group[0]

    def wrong(row: int, column: str, text: str) -> None:
        mistakes.append(Mistake(row, column.partition(":")[2] or column, text))

    options = [one for one in first if one.startswith(OPTION) and any(c[one] for _, c in group)]
    if len(options) > MAX_OPTIONS:
        wrong(first_row, "", f"A product can have at most {MAX_OPTIONS} options.")
    if len(group) > 1 and not options:
        wrong(group[1][0], "", "This product is there twice. Fill in an option, or remove a row.")
    if len(group) > MAX_VARIANTS:
        wrong(first_row, "", f"A product can have at most {MAX_VARIANTS} versions.")
    names = {cells["name"].casefold() for _, cells in group if cells["name"]}
    if len(names) > 1:
        wrong(group[1][0], "name", "Rows with the same number need the same name.")
    if not names:
        wrong(first_row, "name", "This is missing.")
    prices: list[int] = []
    variants: list[dict[str, Any]] = []
    pieces: list[tuple[dict[str, str], int]] = []
    for row, cells in group:
        price = read_price(cells["price"])
        if not price or price > 100_000_000:
            wrong(row, "price", "Write a price such as 12.50.")
        available = cells.get("available", "").casefold()
        if available not in (*YES, *NO):
            wrong(row, "available", "Write yes or no.")
        choices = {}
        for one in options:
            choices[one.partition(":")[2]] = clean_line(cells[one])
            if not cells[one]:
                wrong(row, one, "Each version needs a choice here.")
        counted = cells.get("pieces", "")
        if counted and not (re.fullmatch(r"\d{1,5}", counted) and int(counted) <= MOST_PIECES):
            wrong(row, "pieces", "Write a whole number, or leave it empty.")
        elif counted:
            pieces.append((choices, int(counted)))
        state = "available" if available in YES else "unavailable"
        prices.append(price or 0)
        variants.append({"choices": choices, "price_minor": price or 0, "availability": state})
    if len(mistakes) > before:
        return None

    def text(column: str) -> str:
        return next((cells[column] for _, cells in group if cells.get(column)), "")

    name = clean_line(text("name"))
    given = {
        "name": name,
        "description": clean_text(text("description")) or name,
        "category": clean_line(text("category")) or "Other",
        "price_minor": min(prices),
        "availability": "available" if options else variants[0]["availability"],
        "attributes": [
            {"name": one.partition(":")[2], "value": clean_line(text(one))}
            for one in first
            if one.startswith(DETAIL) and text(one)
        ],
        "options": [
            {"name": n, "values": list(dict.fromkeys(v["choices"][n] for v in variants))}
            for n in (one.partition(":")[2] for one in options)
        ],
        "variants": variants if options else [],
    }
    try:
        content = Content.model_validate(given)
    except ValidationError as problem:
        for one in problem.errors():
            wrong(first_row, *_says(one))
        return None
    number = clean_line(text("number"))
    if len(number) > 40:
        wrong(first_row, "number", "Use at most 40 letters.")
        return None
    written = frozenset(
        one.partition(":")[0] for _, cells in group for one, cell in cells.items() if cell
    )
    return Found([row for row, _ in group], number, content, pieces, written)


def _says(problem: Any) -> tuple[str, str]:
    place = str(problem["loc"][0]) if problem["loc"] else ""
    if problem["type"] == "string_too_short":
        return place, "This is missing."
    if problem["type"] == "string_too_long":
        return place, f"Use at most {problem['ctx']['max_length']} letters."
    if problem["type"] == "value_error":
        return "", str(problem["ctx"]["error"])
    return place, "This cannot be right."


def safe_cell(value: object) -> str:
    """A text that a table program would take for a formula gets a mark, so that it stays one."""
    text = str(value)
    return MARK + text if text[:1] in (*FORMULA, "\t", "\r") else text


def write_table(rows: Sequence[Sequence[object]]) -> str:
    text = io.StringIO()
    csv.writer(text).writerows([safe_cell(cell) for cell in row] for row in rows)
    return "\ufeff" + text.getvalue()  # the mark lets table programs read all letters


def wrong_rows(table: Table) -> str:
    """All rows of every product with a mistake, for correcting and bringing in again."""
    right = {row for one in table.products for row in one.rows}
    wrong = [cells for row, cells in zip(table.rows, table.lines, strict=True) if row not in right]
    return write_table([table.header, *([_plain(cell) for cell in cells] for cells in wrong)])
