"""Reading tables: every program writes them in another way (006, FR-516, FR-517)."""

import csv
import io

import pytest

from store_builder.commerce.table import (
    EXAMPLE,
    NotATable,
    read_price,
    read_table,
    write_table,
    wrong_rows,
)


def table(text: str, code: str = "utf-8") -> bytes:
    return text.encode(code)


def mistakes(data: bytes) -> list[tuple[int, str, str]]:
    return [(one.row, one.column, one.text) for one in read_table(data).mistakes]


def test_the_example_works_without_a_change() -> None:
    found = read_table(table(write_table(EXAMPLE)))
    assert found.mistakes == [] and [one.number for one in found.products] == ["C-1", "T-1"]
    candle, shirt = found.products
    assert candle.content.price_minor == 1250 and candle.pieces == [({}, 20)]
    assert candle.content.attributes[0].model_dump() == {"name": "Material", "value": "Beeswax"}
    assert shirt.rows == [3, 4, 5] and shirt.content.price_minor == 1800
    assert shirt.content.options[0].values == ["Small", "Medium", "Large"]
    assert [one.price_minor for one in shirt.content.variants] == [1800, 1800, 2000]
    assert shirt.pieces[2] == ({"Size": "Large"}, 0)
    assert "description" in shirt.given and "option" not in candle.given


@pytest.mark.parametrize("sign", [",", ";", "\t"])
@pytest.mark.parametrize("code", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_signs_and_letters(sign: str, code: str) -> None:
    text = f"Name{sign}PRICE{sign}Category\r\nCafé “Noir”{sign}4.5{sign}Drinks\r\n"
    [one] = read_table(table(text, code)).products
    assert (one.content.name, one.content.price_minor) == ("Café “Noir”", 450)


def test_prices() -> None:
    known = {
        "12.50": 1250, "12,50": 1250, "12.5": 1250, "12": 1200, "$12": 1200, "KES 1,200": 120_000,
        "1.200,50": 120_050, "1,200.50": 120_050, "1 200": 120_000, "0.05": 5,
        "1,234,567": 123_456_700,
        "1.200": 120_000,
    }  # fmt: skip
    assert {text: read_price(text) for text in known} == known
    for wrong in ("", "free", "-5", "1,2,3", "12.345.6", "1..2"):
        assert read_price(wrong) is None, wrong


def test_a_line_inside_a_cell_and_empty_rows() -> None:
    text = (
        'name,price,description\n"Tall, green jar",5,"First line\nsecond ""line"""\n,,\n\nBox,6,\n'
    )
    first, second = read_table(table(text)).products
    assert first.content.name == "Tall, green jar"
    assert first.content.description == 'First line\nsecond "line"'
    # The program counts the row of the table, not the line of the file.
    assert (first.rows, second.content.description, second.content.category) == (
        [2],
        "Box",
        "Other",
    )


def test_formulas_are_only_texts() -> None:
    evil = '=HYPERLINK("http://x")'
    data = table(write_table([["name", "price", "description"], [evil, "5", "+1"]]))
    assert b"'=HYPERLINK" in data
    [one] = read_table(data).products
    assert one.content.name == evil and one.content.description == "+1"
    [again] = csv.reader(io.StringIO(write_table([[evil]]).lstrip("\ufeff")))
    assert again == ["'" + evil]


def test_each_mistake_has_its_row() -> None:
    text = (
        "number,name,price,pieces,available,option: Size\n"
        "1,Good,5,3,yes,\n"
        "2,,5,,,\n"
        "3,No price,,,,\n"
        "4,Pieces,5,many,,\n"
        "5,Maybe,5,,perhaps,\n"
        "6,Half,5,,,Small\n"
        "6,Half,6,,,\n"
        "7,One,5,,,Small\n"
        "7,Other,5,,,Large\n"
        "8,Same,5,,,Small\n"
        "8,Same,5,,,Small\n"
        f"9,{'x' * 121},5,,,\n"
        "10,Fine too,7,,no,\n"
    )
    found = read_table(table(text))
    assert [one.content.name for one in found.products] == ["Good", "Fine too"]
    assert found.products[1].content.availability == "unavailable"
    assert [(one.row, one.column) for one in found.mistakes] == [
        (3, "name"), (4, "price"), (5, "pieces"), (6, "available"), (8, "Size"), (10, "name"),
        (11, ""), (13, "name"),
    ]  # fmt: skip
    # The wrong ones come back whole, also the right row of a wrong product.
    back = list(csv.reader(io.StringIO(wrong_rows(found).lstrip("\ufeff"))))
    assert back[0][0] == "number" and [row[0] for row in back[1:]] == [*"2345667788", "9"]


def test_the_same_product_twice() -> None:
    found = mistakes(table("name,price\nCandle,5\ncandle,6\n"))
    assert found == [(3, "", "This product is there twice. Fill in an option, or remove a row.")]


def test_too_many_cells() -> None:
    assert mistakes(table("name,price\nCandle,5,extra\n"))[0][0] == 2
    assert mistakes(table("name,price\nCandle,5,,\n")) == []


@pytest.mark.parametrize(
    ("data", "says"),
    [
        (b"PK\x03\x04rest", "Save it there as CSV"),
        (b"\x00\x01\x02", "not a table"),
        (b"", "no products"),
        (b"name,price\n", "no products"),
        (b"name,cost\nA,5\n", "“cost” is not known"),
        (b"name\nA\n", "“price” is missing"),
        (b"name,price,Name\nA,5,B\n", "there twice"),
        (b"name,price,option:\nA,5,B\n", "not known"),
        (b"name,price\n" + b"A,5\n" * 501, "too many rows"),
        (b"x" * 1_000_001, "too large"),
    ],
)
def test_files_that_are_no_table(data: bytes, says: str) -> None:
    with pytest.raises(NotATable, match=says):
        read_table(data)


def test_sixty_products_with_five_mistakes() -> None:
    lines = [f"P{n},Product {n},{'' if n in (7, 19, 30, 44, 60) else n}" for n in range(1, 61)]
    found = read_table(table("number,name,price\n" + "\n".join(lines)))
    assert len(found.products) == 55
    assert [one.row for one in found.mistakes] == [8, 20, 31, 45, 61]
