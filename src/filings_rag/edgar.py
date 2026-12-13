"""Downloads from SEC EDGAR. Each file is saved once and then read from disk."""

import json
import os
import time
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


def annual_reports(cik: int) -> list[dict]:
    """List a company's recent 10-Ks, newest first. Amendments (10-K/A) are left out."""
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    recent = json.loads(fetch(url, RAW / str(cik) / "submissions.json"))["filings"]["recent"]
    rows = [dict(zip(recent, values, strict=True)) for values in zip(*recent.values(), strict=True)]
    return [row for row in rows if row["form"] == "10-K"]


def filing_html(cik: int, report: dict) -> bytes:
    """Return the main document of one entry from `annual_reports`."""
    accession, name = report["accessionNumber"], report["primaryDocument"]
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{name}"
    return fetch(url, RAW / str(cik) / accession / name)
