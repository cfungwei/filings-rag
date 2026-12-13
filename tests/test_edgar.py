import json

import httpx
import pytest

from filings_rag import edgar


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


def test_lists_only_original_annual_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(edgar, "RAW", tmp_path)
    recent = {"form": ["10-Q", "10-K", "10-K/A"], "accessionNumber": ["1", "2", "3"]}
    path = tmp_path / "320193" / "submissions.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"filings": {"recent": recent}}))
    assert [r["accessionNumber"] for r in edgar.annual_reports(320193)] == ["2"]
