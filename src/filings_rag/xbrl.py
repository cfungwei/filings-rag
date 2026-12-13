"""Read the XBRL facts a company tagged in its Filing.

These are the answer key. Only ingest, scoring and training may use this module, never the code
that answers questions (docs/adr/0002).
"""

import re
import warnings
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

WORDS = "no one two three four five six seven eight nine ten eleven twelve".split()
NUMBER_WORDS = {word: n for n, word in enumerate(WORDS)} | {"none": 0, "zero": 0}


class FactError(Exception):
    """A tag is written in a way this module does not handle."""


@dataclass(frozen=True)
class Fact:
    concept: str  # Such as "us-gaap:Assets"
    # What the figure is broken down by, such as (("srt:ProductOrServiceAxis",
    # "aapl:IPhoneMember"),). Empty for a company-wide figure.
    dimensions: tuple[tuple[str, str], ...]
    unit: str  # Such as "USD", "shares" or "USD/shares"
    period_start: date | None  # None for a balance on a single date
    period_end: date
    value: Decimal
    # How far it is rounded: -6 means to the nearest million, None means exact.
    decimals: int | None


def read_facts(html: bytes) -> list[Fact]:
    """Return every tagged figure once, in its most precise form.

    A Filing often repeats a figure, such as 130,497 million in a Table and $130.5 billion in text.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    contexts = {tag["id"]: _context(tag) for tag in soup.find_all("xbrli:context")}
    units = {tag["id"]: _unit(tag) for tag in soup.find_all("xbrli:unit")}

    facts: dict[tuple, Fact] = {}
    for tag in soup.find_all("ix:nonfraction"):
        if tag.get("xsi:nil") == "true":
            continue  # Tagged as having no value.
        dimensions, start, end = contexts[tag["contextref"]]
        decimals = tag.get("decimals", "INF")
        fact = Fact(
            tag["name"],
            dimensions,
            units[tag["unitref"]],
            start,
            end,
            _value(tag),
            None if decimals == "INF" else int(decimals),
        )
        key = (fact.concept, fact.dimensions, fact.unit, start, end)
        if key not in facts or _precision(fact) > _precision(facts[key]):
            facts[key] = fact
    return list(facts.values())


def _precision(fact: Fact) -> float:
    return float("inf") if fact.decimals is None else fact.decimals


def _value(tag: Tag) -> Decimal:
    text = tag.get_text().strip().lower()
    style = (tag.get("format") or "").split(":")[-1]
    if style in ("fixed-zero", "zerodash"):
        return Decimal(0)
    if style == "numwordsen" and text in NUMBER_WORDS:
        value = Decimal(NUMBER_WORDS[text])
    elif style in ("", "num-dot-decimal", "numdotdecimal") and re.fullmatch(r"[\d,.]*\d", text):
        value = Decimal(text.replace(",", ""))
    else:
        raise FactError(f"Can't read {text!r} in format {style!r} for {tag['name']}")
    value = value.scaleb(int(tag.get("scale") or 0))
    return -value if tag.get("sign") == "-" else value


def _context(tag: Tag) -> tuple[tuple[tuple[str, str], ...], date | None, date]:
    members = tag.find_all(["xbrldi:explicitmember", "xbrldi:typedmember"])
    dimensions = tuple(sorted((m["dimension"], m.get_text().strip()) for m in members))

    def day(name: str) -> date | None:
        found = tag.find(f"xbrli:{name}")
        return found and date.fromisoformat(found.get_text().strip()[:10])

    start, end = day("startdate"), day("enddate") or day("instant")
    # The SEC's data treats a period of one day as a single date, so this does too.
    return dimensions, None if start == end else start, end


def _unit(tag: Tag) -> str:
    """Return "USD" for iso4217:USD, and "USD/shares" for one unit divided by another."""
    return "/".join(m.get_text().strip().split(":")[-1] for m in tag.find_all("xbrli:measure"))
