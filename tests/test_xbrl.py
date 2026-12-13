"""Checks the XBRL fact reader on saved Filings, and with `-m corpus` against the SEC's own data."""

import gzip
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path

import pytest

from filings_rag import corpus, edgar
from filings_rag.xbrl import FactError, read_facts

REVENUE = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"


@cache
def facts(name):
    path = Path(__file__).with_name("fixtures") / f"{name}.htm.gz"
    return read_facts(gzip.decompress(path.read_bytes()))


def find(name, concept, dimensions=()):
    return {
        (fact.period_start, fact.period_end): fact.value
        for fact in facts(name)
        if fact.concept == concept and fact.dimensions == dimensions
    }


def test_reads_company_wide_and_product_figures():
    year = date(2024, 9, 29), date(2025, 9, 27)
    iphone = (("srt:ProductOrServiceAxis", "aapl:IPhoneMember"),)
    assert find("aapl-20250927", REVENUE)[year] == 416_161_000_000
    assert find("aapl-20250927", REVENUE, iphone)[year] == 209_586_000_000


def test_balances_have_a_single_date():
    assets = find("aapl-20250927", "us-gaap:Assets")
    assert assets[None, date(2025, 9, 27)] == 359_241_000_000


def tag(text, **attributes):
    attributes = {"name": "us-gaap:Debt", "contextRef": "c", "unitRef": "u"} | attributes
    written = " ".join(f'{name}="{value}"' for name, value in attributes.items())
    return f"<ix:nonFraction {written}>{text}</ix:nonFraction>"


def read(*tags, start="2024-01-01", end="2024-12-31"):
    return read_facts(
        f"""<html><body>
        <xbrli:context id="c"><xbrli:period><xbrli:startDate>{start}</xbrli:startDate>
        <xbrli:endDate>{end}</xbrli:endDate></xbrli:period></xbrli:context>
        <xbrli:unit id="u"><xbrli:divide>
        <xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
        <xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator>
        </xbrli:divide></xbrli:unit>{"".join(tags)}</body></html>""".encode()
    )


@pytest.mark.parametrize(
    ("written", "value"),
    [
        (tag("1,234.5", scale="6"), "1234500000"),
        (tag("7.46", sign="-"), "-7.46"),
        (tag("4.1", scale="-2"), "0.041"),
        (tag("—", format="ixt:fixed-zero", scale="6"), "0"),
        (tag("Two", format="ixt-sec:numwordsen"), "2"),
    ],
)
def test_values(written, value):
    (fact,) = read(written)
    assert fact.value == Decimal(value)
    assert fact.unit == "USD/shares"


def test_keeps_the_most_precise_of_repeated_figures():
    rounded = tag("130.5", scale="9", decimals="-8")
    exact = tag("130,497", scale="6", decimals="-6")
    for order in [(rounded, exact), (exact, rounded)]:
        (fact,) = read(*order)
        assert (fact.value, fact.decimals) == (130_497_000_000, -6)


def test_a_one_day_period_is_a_single_date():
    (fact,) = read(tag("5"), start="2024-05-01", end="2024-05-01")
    assert (fact.period_start, fact.period_end) == (None, date(2024, 5, 1))


def test_empty_tags_are_skipped():
    assert read(tag("", **{"xsi:nil": "true"})) == []


def test_unknown_wording_stops_the_load():
    with pytest.raises(FactError, match="umpteen"):
        read(tag("umpteen", format="ixt-sec:numwordsen"))


@pytest.mark.corpus
@pytest.mark.parametrize("ticker", corpus.COMPANIES)
def test_company_wide_facts_match_the_secs_data(ticker):
    """Sign, size, unit and dates. The SEC publishes only company-wide figures."""
    published = [
        (f"{taxonomy}:{concept}", unit, row)
        for taxonomy, concepts in edgar.company_facts(corpus.COMPANIES[ticker].cik)["facts"].items()
        for concept, detail in concepts.items()
        for unit, rows in detail["units"].items()
        for row in rows
    ]
    for filing in corpus.filings(ticker):
        ours = {
            (f.concept, f.unit, str(f.period_start or ""), str(f.period_end)): f.value
            for f in read_facts(filing.html())
            if not f.dimensions
        }
        checked = 0
        for concept, unit, row in published:
            if row["accn"] == filing.report["accessionNumber"]:
                value = ours[concept, unit, row.get("start", ""), row["end"]]
                # The SEC rounds Microsoft's par value of $0.00000625 to six places.
                assert round(value, 6) == Decimal(str(row["val"])), (concept, row)
                checked += 1
        assert checked > 400
