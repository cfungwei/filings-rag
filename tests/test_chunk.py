import re

import pytest
from test_parse import FILINGS, html, parse_item

from filings_rag.chunk import Chunking, chunk_filing, count_tokens
from filings_rag.parse import Item, Row, Table, parse_filing

SOURCE = "Apple (AAPL) | 2025 Filing"


def sales(rows=2, label="Mac"):
    return Table(
        ["2025", "2024"],
        [Row(f"{label} {n}", [f"1,00{n % 10}", "(5)"], [[], []]) for n in range(rows)],
        caption="Net sales by product",
        units="in millions",
    )


def chunk(*blocks, **settings):
    return chunk_filing([Item("7", "Discussion", list(blocks))], SOURCE, Chunking(**settings))


def words(n):
    return " ".join(["word"] * n) + "."


def test_every_chunk_says_where_it_is_from():
    chunks = chunk("Sales rose.", sales())
    assert [c.text.split("\n")[0] for c in chunks] == [f"{SOURCE} | Item 7: Discussion"] * 2


def test_table_as_markdown():
    (found,) = chunk(sales())
    assert found.text.split("\n")[1:] == [
        "Net sales by product",
        "| in millions | 2025 | 2024 |",
        "|-|-|-|",
        "| Mac 0 | 1,000 | (5) |",
        "| Mac 1 | 1,001 | (5) |",
    ]
    assert (found.table_number, found.caption) == (1, "Net sales by product")


def test_table_as_rows():
    (found,) = chunk(sales(), tables="rows")
    assert found.text.split("\n")[2] == "Mac 0, in millions: 2025: 1,000; 2024: (5)"


def test_a_split_table_repeats_its_headers():
    chunks = chunk(sales(rows=40), max_tokens=200)
    assert len(chunks) > 1
    assert all("| in millions | 2025 | 2024 |" in c.text for c in chunks)
    assert {c.table_number for c in chunks} == {1}
    assert sum(c.text.count("| Mac") for c in chunks) == 40


def test_notes_stay_with_their_table():
    table, text = chunk(sales(label="Mac (1)"), "(1) Includes repairs.", "(2) Not a note here.")
    assert table.text.endswith("(1) Includes repairs.")
    assert "(2)" in text.text and "(1)" not in text.text


def test_paragraphs_are_kept_whole_and_items_apart():
    items = [Item("1", "Business", [words(60)] * 5), Item("2", "Properties", ["Offices."])]
    chunks = chunk_filing(items, SOURCE, Chunking(max_tokens=200))
    assert [c.item for c in chunks] == ["1", "1", "2"]
    assert [c.text.count(words(60)) for c in chunks] == [3, 2, 0]


def test_a_heading_moves_to_the_chunk_it_introduces():
    first, second = chunk(words(100), "Liquidity", words(100), max_tokens=150)
    assert "Liquidity" not in first.text
    assert "Liquidity\nword" in second.text


def test_a_long_paragraph_is_split_between_sentences():
    chunks = chunk(" ".join([f"The U.S. market {words(40)}"] * 6), max_tokens=150)
    assert len(chunks) > 1
    assert all(c.text.split("\n")[1].startswith("The U.S. market word") for c in chunks)


def test_overlap_repeats_whole_paragraphs():
    paragraphs = [f"{name} {words(50)}" for name in ("First", "Second", "Third")]
    chunks = chunk(*paragraphs, max_tokens=140, overlap_tokens=60)
    assert ["Second" in c.text for c in chunks] == [True, True]


@pytest.mark.parametrize("name", FILINGS)
@pytest.mark.parametrize("tables", ["markdown", "rows"])
def test_nothing_is_lost_and_nothing_is_too_long(name, tables):
    items = parse_filing(html(name))
    chunks = chunk_filing(items, SOURCE, Chunking(tables=tables))
    assert max(count_tokens(c.text) for c in chunks) <= 500
    for item in items:
        text = " ".join(c.text.split("\n", 1)[1] for c in chunks if c.item == item.number)
        kept = set(text.split())
        for block in item.blocks:
            parts = [block] if isinstance(block, str) else [block.caption, *block.columns]
            if isinstance(block, Table):
                parts += [t for row in block.rows for t in (row.label, *row.cells)]
            for word in " ".join(parts).split():
                assert word in kept or re.search(re.escape(word), text), word


def test_hidden_tags_never_reach_a_chunk():
    blocks = parse_item(
        '<ix:header><xbrli:context id="c-1">secret</xbrli:context></ix:header>'
        '<p>Sales were <ix:nonFraction name="us-gaap:Revenues">416</ix:nonFraction>.</p>'
    )
    (found,) = chunk(*blocks)
    assert found.text.endswith("\nSales were 416.")
