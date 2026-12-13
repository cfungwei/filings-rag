import json

import httpx
import pytest

from filings_rag import corpus, edgar


@pytest.fixture
def requests(monkeypatch):
    """Replace the network with a stub that records each request."""
    sent = []

    def get(url, headers, timeout):
        sent.append((url, headers))
        return httpx.Response(200, content=b"body", request=httpx.Request("GET", url))

    monkeypatch.setattr(edgar.httpx, "get", get)
    monkeypatch.setattr(edgar, "SECONDS_BETWEEN_REQUESTS", 0)
    monkeypatch.setenv("SEC_CONTACT", "someone@example.com")
    return sent


def test_downloads_once_then_reads_from_disk(requests, tmp_path):
    path = tmp_path / "a" / "file.htm"
    assert edgar.fetch("https://example.com/x", path) == b"body"
    assert edgar.fetch("https://example.com/x", path) == b"body"
    assert len(requests) == 1
    assert "someone@example.com" in requests[0][1]["User-Agent"]


def test_will_not_download_without_a_contact(requests, tmp_path, monkeypatch):
    monkeypatch.delenv("SEC_CONTACT")
    with pytest.raises(RuntimeError, match="SEC_CONTACT"):
        edgar.fetch("https://example.com/x", tmp_path / "file.htm")
    assert not requests


@pytest.fixture
def submissions(tmp_path, monkeypatch):
    """Save filing lists for Apple: a recent one and an older one."""
    monkeypatch.setattr(edgar, "RAW", tmp_path)
    folder = tmp_path / "320193"
    folder.mkdir()

    def save(recent, older):
        filings = {"recent": _columns(recent), "files": [{"name": "older.json"}]}
        (folder / "submissions.json").write_text(json.dumps({"filings": filings}))
        (folder / "older.json").write_text(json.dumps(_columns(older)))

    return save


def _columns(rows):
    names = ("form", "reportDate", "accessionNumber")
    return {name: [row[i] for row in rows] for i, name in enumerate(names)}


def test_lists_original_annual_reports_from_every_file(submissions):
    submissions(
        recent=[("10-Q", "2025-06-28", "1"), ("10-K", "2024-09-28", "2"), ("10-K/A", "", "3")],
        older=[("8-K", "", "4"), ("10-K", "2023-09-30", "5")],
    )
    assert [r["accessionNumber"] for r in edgar.annual_reports(320193)] == ["2", "5"]


def test_corpus_takes_one_filing_for_each_year(submissions):
    submissions(
        recent=[("10-K", "2026-09-26", "1"), ("10-K", "2025-09-27", "2")],
        older=[
            ("10-K", "2024-09-28", "3"),
            ("10-K", "2023-09-30", "4"),
            ("10-K", "2022-09-24", "5"),
        ],
    )
    found = corpus.filings("AAPL")
    assert [(f.filing_year, f.report["accessionNumber"]) for f in found] == [
        (2023, "4"),
        (2024, "3"),
        (2025, "2"),
    ]


def test_corpus_stops_if_a_year_is_missing(submissions):
    submissions(recent=[("10-K", "2025-09-27", "1")], older=[("10-K", "2023-09-30", "2")])
    with pytest.raises(RuntimeError, match="AAPL"):
        corpus.filings("AAPL")
