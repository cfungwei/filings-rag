"""These need the database: docker compose up -d --wait"""

import gzip
from pathlib import Path

import psycopg
import pytest

from filings_rag.chunk import Chunking
from filings_rag.corpus import Filing
from filings_rag.db import connect
from filings_rag.ingest import add_chunks, add_filing, create_tables

FIXTURE = Path(__file__).with_name("fixtures") / "aapl-20250927.htm.gz"
REPORT = {
    "accessionNumber": "0000320193-25-000079",
    "primaryDocument": "aapl-20250927.htm",
    "reportDate": "2025-09-27",
    "filingDate": "2025-10-31",
}


@pytest.fixture
def conn(monkeypatch):
    """An owner connection to empty tables. Everything is rolled back afterwards."""
    monkeypatch.setattr(Filing, "html", lambda self: gzip.decompress(FIXTURE.read_bytes()))
    with connect("owner") as conn:
        create_tables(conn)
        conn.execute("DELETE FROM filings.filing")
        yield conn
        conn.rollback()


def test_a_second_run_adds_nothing(conn):
    filing = Filing("AAPL", 2025, REPORT)
    added = add_filing(conn, filing)
    assert added > 800
    assert add_filing(conn, filing) == 0
    assert conn.execute("SELECT count(*) FROM xbrl.fact").fetchone() == (added,)


def test_chunks_are_added_once_for_each_setting(conn):
    filing = Filing("AAPL", 2025, REPORT)
    add_filing(conn, filing)
    added = add_chunks(conn, filing, Chunking())
    assert added > 100
    assert add_chunks(conn, filing, Chunking()) == 0
    assert add_chunks(conn, filing, Chunking(tables="rows")) > 100
    conn.execute("SET LOCAL ROLE filings_app")
    stored = conn.execute("SELECT count(*) FROM filings.chunk WHERE chunking = '500-0-markdown'")
    assert stored.fetchone() == (added,)


def test_scoring_can_look_up_a_product_figure(conn):
    add_filing(conn, Filing("AAPL", 2025, REPORT))
    conn.execute("SET LOCAL ROLE filings_eval")
    found = conn.execute(
        """SELECT value FROM xbrl.fact JOIN filings.filing USING (accession)
        WHERE ticker = 'AAPL' AND unit = 'USD' AND fact.period_end = '2025-09-27'
        AND dimensions = '{"srt:ProductOrServiceAxis": "aapl:IPhoneMember"}'
        AND concept = 'us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax'"""
    ).fetchall()
    assert found == [(209_586_000_000,)]


def test_answering_code_can_read_filings_but_not_facts(conn):
    add_filing(conn, Filing("AAPL", 2025, REPORT))
    conn.execute("SET LOCAL ROLE filings_app")
    assert conn.execute("SELECT count(*) FROM filings.filing").fetchone() == (1,)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT count(*) FROM xbrl.fact")
