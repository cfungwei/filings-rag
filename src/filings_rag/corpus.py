"""The Corpus: the fixed set of Filings that questions are asked about (ADR 0003)."""

from dataclasses import dataclass
from itertools import takewhile

from filings_rag import edgar


@dataclass(frozen=True)
class Company:
    name: str
    cik: int  # The SEC's number for the company


COMPANIES = {
    "AAPL": Company("Apple", 320193),
    "MSFT": Company("Microsoft", 789019),
    "NVDA": Company("Nvidia", 1045810),
    "GOOGL": Company("Alphabet", 1652044),
    "AMZN": Company("Amazon", 1018724),
    "META": Company("Meta", 1326801),
    "AVGO": Company("Broadcom", 1730168),
    "ORCL": Company("Oracle", 1341439),
    "CRM": Company("Salesforce", 1108524),
    "AMD": Company("AMD", 2488),
}
FILING_YEARS = (2023, 2024, 2025)


@dataclass(frozen=True)
class Filing:
    ticker: str
    filing_year: int
    report: dict  # EDGAR's entry for the Filing

    @property
    def name(self) -> str:
        return f"{COMPANIES[self.ticker].name} ({self.ticker}) | {self.filing_year} Filing"

    @property
    def url(self) -> str:
        return edgar.filing_url(COMPANIES[self.ticker].cik, self.report)

    def html(self) -> bytes:
        return edgar.filing_html(COMPANIES[self.ticker].cik, self.report)


def filings(ticker: str) -> list[Filing]:
    """Return one company's Filings in the Corpus, oldest first."""
    reports = takewhile(
        lambda report: _filing_year(report) >= FILING_YEARS[0],
        edgar.annual_reports(COMPANIES[ticker].cik),
    )
    found = [Filing(ticker, _filing_year(report), report) for report in reports]
    found = sorted((f for f in found if f.filing_year in FILING_YEARS), key=lambda f: f.filing_year)
    if tuple(f.filing_year for f in found) != FILING_YEARS:
        raise RuntimeError(f"{ticker}: expected one 10-K for each of {FILING_YEARS}, got {found}")
    return found


def _filing_year(report: dict) -> int:
    # All ten companies name a fiscal year after the calendar year it ends in. That is not
    # true of every company, so check it before adding one.
    return int(report["reportDate"][:4])
