"""Checks the parser on three saved Filings.

The XBRL tags hidden in each Filing give the true size, scale and date of every tagged figure.
The parser never reads them, so here they serve as an independent check (docs/adr/0002).
"""

import gzip
import re
import warnings
from functools import cache
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from filings_rag.parse import ParseError, Table, parse_filing, parse_number

APPLE, ALPHABET, NVIDIA = "aapl-20250927", "goog-20251231", "nvda-20250126"
FILINGS = [APPLE, ALPHABET, NVIDIA]


@cache
def html(name):
    return gzip.decompress(
        Path(__file__).with_name("fixtures").joinpath(f"{name}.htm.gz").read_bytes()
    )


@cache
def items(name):
    return {item.number: item for item in parse_filing(html(name))}


def tables(name):
    return [b for item in items(name).values() for b in item.blocks if isinstance(b, Table)]


def tagged_cells(name):
    """Yield (table, row, column header, printed text, XBRL tag) for tagged figures."""
    for table in tables(name):
        for row in table.rows:
            for header, text, sources in zip(table.columns, row.cells, row.sources, strict=True):
                for source in sources:
                    for tag in source.find_all("ix:nonfraction"):
                        yield table, row, header, text, tag


def find(name, item, label):
    """Return the first row with this label, as {column header: printed text}."""
    for block in items(name)[item].blocks:
        if isinstance(block, Table):
            for row in block.rows:
                if row.label == label:
                    return block, dict(zip(block.columns, row.cells, strict=True))
    raise AssertionError(f"No row {label!r} in Item {item} of {name}")


@pytest.mark.parametrize("name", FILINGS)
def test_finds_all_23_items_in_order(name):
    assert list(items(name)) == (
        "1 1A 1B 1C 2 3 4 5 6 7 7A 8 9 9A 9B 9C 10 11 12 13 14 15 16".split()
    )


@pytest.mark.parametrize("name", FILINGS)
def test_figures_match_their_tags(name):
    """Size only: XBRL signs follow the concept, not what is printed."""
    checked = 0
    for _, row, _, text, tag in tagged_cells(name):
        if re.search(r"[\d—]%?\s*[–-]\s*\d", text):
            continue  # A range such as "0.03% – 5.75%" is kept as text.
        digits = re.sub(r"[^\d.]", "", tag.get_text())
        assert abs(parse_number(text)) == float(digits or 0), (row.label, text)
        checked += 1
    assert checked > 800


@pytest.mark.parametrize("name", FILINGS)
def test_every_tagged_figure_in_a_table_is_kept(name):
    in_cells = {tag["id"] for *_, tag in tagged_cells(name)}
    words = [row.label for table in tables(name) for row in table.rows]
    words += [b for item in items(name).values() for b in item.blocks if isinstance(b, str)]
    text = "\n".join(words)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        soup = BeautifulSoup(html(name), "lxml")
    for tag in soup.find_all("ix:nonfraction"):
        if tag.find_parent("table") and tag["id"] not in in_cells:
            assert tag.get_text().strip() in text


@pytest.mark.parametrize("name", FILINGS)
def test_units_match_the_tags_scale(name):
    for table, row, _, text, tag in tagged_cells(name):
        if word := {"6": "million", "3": "thousand"}.get(tag.get("scale")):
            assert word in table.units.lower(), (table.caption, row.label, text)


@pytest.mark.parametrize("name", FILINGS)
def test_column_years_match_the_tags_dates(name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        soup = BeautifulSoup(html(name), "lxml")
    ends = {
        c["id"]: int((c.find("xbrli:enddate") or c.find("xbrli:instant")).get_text().strip()[:4])
        for c in soup.find_all("xbrli:context")
    }
    checked = 0
    for _, row, header, _, tag in tagged_cells(name):
        if years := {int(y) for y in re.findall(r"\b20\d\d\b", header)}:
            end = ends[tag["contextref"]]
            # An opening balance is dated the end of the year before.
            opening = re.search("begin|balance|as of", row.label, re.IGNORECASE)
            assert end in years or (opening and end + 1 in years), (header, row.label, end)
            checked += 1
    assert checked > 700


def test_newest_year_first():
    table, sales = find(APPLE, "8", "Total net sales")
    assert list(sales.values()) == ["416,161", "391,035", "383,285"]
    assert list(sales)[0] == "Years ended September 27, 2025"
    assert "CONSOLIDATED STATEMENTS OF OPERATIONS" in table.caption
    assert table.units.startswith("In millions")


def test_oldest_year_first():
    _, revenues = find(ALPHABET, "7", "Consolidated revenues")
    assert revenues["Year Ended December 31, 2024"] == "$350,018"
    assert revenues["Year Ended December 31, 2025"] == "$402,836"


def test_nvidia_statements_are_under_item_15():
    table, revenue = find(NVIDIA, "15", "Revenue")
    assert revenue["Year Ended Jan 26, 2025"] == "$130,497"
    assert "Consolidated Statements of Income" in table.caption
    assert not any(isinstance(b, Table) for b in items(NVIDIA)["8"].blocks)


def test_brackets_are_negative():
    _, other = find(APPLE, "8", "Other income/(expense), net")
    assert [parse_number(v) for v in other.values()] == [-321, 269, -565]


def test_stacked_years_become_separate_tables():
    found = [t for t in tables(ALPHABET) if t.rows[0].label == "Derivatives assets"]
    found = [t for t in found if "Gross Amounts Recognized" in t.columns[0]]
    assert [(t.columns[0][:23], t.rows[0].cells[0]) for t in found] == [
        ("As of December 31, 2024", "$1,776"),
        ("As of December 31, 2025", "$842"),
    ]


def test_second_label_column_keeps_its_rows():
    table = next(t for t in tables(ALPHABET) if "reclassified from AOCI" in t.caption)
    row = next(r for r in table.rows if r.cells[0] == "Other income (expense), net")
    assert [parse_number(v) for v in row.cells[1:]] == [-1497, -1008, 213]


def test_ranges_are_rows_not_headers():
    _, rate = find(NVIDIA, "15", "Risk-free interest rate")
    assert list(rate.values()) == ["3.6%-5.4%", "3.9%-5.5%", "—%-4.6%"]


def test_continued_table_takes_the_headers_above_it():
    _, margin = find(APPLE, "7", "Total gross margin percentage")
    assert list(margin) == ["2025", "2024", "2023"]


@pytest.mark.parametrize("name", FILINGS)
def test_page_headers_and_footers_are_removed(name):
    text = [b for item in items(name).values() for b in item.blocks if isinstance(b, str)]
    assert not [t for t in text if re.search(r"Form 10-K \| \d+$|^Table of Contents|^\d+\.?$", t)]


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1,234", 1234),
        ("$307,003", 307003),
        ("(321)", -321),
        ("$(7,603)", -7603),
        ("($48)", -48),
        ("46.9%", 46.9),
        ("(7)%", -7),
        ("—", 0),
        ("$—", 0),
        ("0.03% – 5.75%", None),
        ("N/A", None),
        ("", None),
    ],
)
def test_parse_number(text, value):
    assert parse_number(text) == value


def test_missing_item_stops_the_parse():
    with pytest.raises(ParseError, match="Items missing.*'7'"):
        parse_filing(re.sub(rb"Item 7\.", b"Part 7", html(APPLE)))
