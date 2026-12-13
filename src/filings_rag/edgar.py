"""Downloads from SEC EDGAR. Each file is saved once and then read from disk."""

import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

import httpx

RAW = Path("data/raw")
# The SEC allows 10 requests a second. This stays well below it.
SECONDS_BETWEEN_REQUESTS = 0.25

_last_request = 0.0


def fetch(url: str, path: Path) -> bytes:
    """Return the file at `path`, downloading it from `url` first if it isn't there."""
    global _last_request
    if path.exists():
        return path.read_bytes()
    contact = os.environ.get("SEC_CONTACT")
    if not contact:
        raise RuntimeError("Set SEC_CONTACT to a contact email, which the SEC asks for (see .env)")
    time.sleep(max(0.0, _last_request + SECONDS_BETWEEN_REQUESTS - time.monotonic()))
    response = httpx.get(url, headers={"User-Agent": f"filings-rag {contact}"}, timeout=60)
    _last_request = time.monotonic()
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(response.content)
    partial.replace(path)
    return response.content


def annual_reports(cik: int) -> Iterator[dict]:
    """Yield a company's 10-Ks, newest first. Amendments (10-K/A) are left out.

    EDGAR lists recent submissions in one file and older ones in others, which are
    downloaded only if the caller reads that far.
    """
    folder = RAW / str(cik)
    url = "https://data.sec.gov/submissions/"
    filings = json.loads(fetch(f"{url}CIK{cik:010d}.json", folder / "submissions.json"))["filings"]
    yield from _annual_reports_in(filings["recent"])
    for older in filings["files"]:
        name = older["name"]
        yield from _annual_reports_in(json.loads(fetch(url + name, folder / name)))


def _annual_reports_in(columns: dict[str, list]) -> Iterator[dict]:
    for values in zip(*columns.values(), strict=True):
        row = dict(zip(columns, values, strict=True))
        if row["form"] == "10-K":
            yield row


def filing_url(cik: int, report: dict) -> str:
    """Return the address of the main document of one entry from `annual_reports`."""
    folder = report["accessionNumber"].replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{report['primaryDocument']}"


def filing_html(cik: int, report: dict) -> bytes:
    """Return that document."""
    path = RAW / str(cik) / report["accessionNumber"] / report["primaryDocument"]
    return fetch(filing_url(cik, report), path)


def company_facts(cik: int) -> dict:
    """Return the SEC's list of XBRL facts from all of a company's filings.

    It has company-wide figures only, so `xbrl.read_facts` reads the Filings instead and the
    tests compare the two.
    """
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    return json.loads(fetch(url, RAW / str(cik) / "companyfacts.json"))
