"""The Corpus: the fixed set of Filings that questions are asked about (ADR 0003)."""

from dataclasses import dataclass
from itertools import takewhile

from filings_rag import edgar

COMPANIES = {
    "AAPL": 320193,
    "MSFT": 789019,
    "NVDA": 1045810,
    "GOOGL": 1652044,
    "AMZN": 1018724,
    "META": 1326801,
    "AVGO": 1730168,
    "ORCL": 1341439,
    "CRM": 1108524,
    "AMD": 2488,
}
FILING_YEARS = (2023, 2024, 2025)


@dataclass(frozen=True)
class Filing:
    ticker: str
    filing_year: int
    report: dict  # EDGAR's entry for the Filing

    @property
    def url(self) -> str:
        return edgar.filing_url(COMPANIES[self.ticker], self.report)

    def html(self) -> bytes:
        return edgar.filing_html(COMPANIES[self.ticker], self.report)


def filings(ticker: str) -> list[Filing]:
    """Return one company's Filings in the Corpus, oldest first."""
    reports = takewhile(
        lambda report: _filing_year(report) >= FILING_YEARS[0],
        edgar.annual_reports(COMPANIES[ticker]),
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
