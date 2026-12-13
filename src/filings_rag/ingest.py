"""Load the Corpus into the database, adding only what is missing.

uv run --env-file .env ingest
"""

import argparse
from importlib.resources import files

import psycopg
from psycopg.types.json import Jsonb

from filings_rag import corpus, xbrl
from filings_rag.chunk import Chunking, chunk_filing
from filings_rag.db import connect
from filings_rag.parse import parse_filing


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute(files("filings_rag").joinpath("schema.sql").read_text("utf-8"))


def add_filing(conn: psycopg.Connection, filing: corpus.Filing) -> int:
    """Store a Filing and its XBRL facts. Returns the number of facts added."""
    report = filing.report
    accession = report["accessionNumber"]
    added = conn.execute(
        """INSERT INTO filings.filing (accession, ticker, filing_year, period_end, filed, url)
        VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (accession) DO NOTHING""",
        (
            accession,
            filing.ticker,
            filing.filing_year,
            report["reportDate"],
            report["filingDate"],
            filing.url,
        ),
    )
    if not added.rowcount:
        return 0
    facts = xbrl.read_facts(filing.html())
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO xbrl.fact VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    accession,
                    fact.concept,
                    Jsonb(dict(fact.dimensions)),
                    fact.unit,
                    fact.period_start,
                    fact.period_end,
                    fact.value,
                    fact.decimals,
                )
                for fact in facts
            ],
        )
    return len(facts)


def add_chunks(conn: psycopg.Connection, filing: corpus.Filing, settings: Chunking) -> int:
    """Store a Filing's Chunks for these settings. Returns the number added."""
    accession = filing.report["accessionNumber"]
    stored = conn.execute(
        "SELECT 1 FROM filings.chunk WHERE chunking = %s AND accession = %s LIMIT 1",
        (settings.id, accession),
    )
    if stored.fetchone():
        return 0
    chunks = chunk_filing(parse_filing(filing.html()), filing.name, settings)
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO filings.chunk
            (chunking, accession, position, item, table_number, caption, text)
            VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            [
                (settings.id, accession, position, c.item, c.table_number, c.caption, c.text)
                for position, c in enumerate(chunks)
            ],
        )
    return len(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the Corpus, adding only what is missing.")
    parser.add_argument(
        "--rebuild-chunks",
        action="store_true",
        help="delete the stored Chunks first; needed after changing the parser or chunker",
    )
    args = parser.parse_args()
    settings = Chunking()
    with connect("owner") as conn:
        create_tables(conn)
        conn.commit()
        for ticker in corpus.COMPANIES:
            for filing in corpus.filings(ticker):
                facts = add_filing(conn, filing)
                if args.rebuild_chunks:
                    conn.execute(
                        "DELETE FROM filings.chunk WHERE chunking = %s AND accession = %s",
                        (settings.id, filing.report["accessionNumber"]),
                    )
                chunks = add_chunks(conn, filing, settings)
                conn.commit()  # A Filing is stored whole or not at all.
                print(f"{ticker} {filing.filing_year}: added {facts:,} facts, {chunks:,} Chunks")
