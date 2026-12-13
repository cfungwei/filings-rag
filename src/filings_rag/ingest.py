"""Load the Corpus into the database, adding only what is missing.

uv run --env-file .env ingest
"""

from importlib.resources import files

import psycopg
from psycopg.types.json import Jsonb

from filings_rag import corpus, xbrl
from filings_rag.db import connect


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


def main() -> None:
    with connect("owner") as conn:
        create_tables(conn)
        conn.commit()
        for ticker in corpus.COMPANIES:
            for filing in corpus.filings(ticker):
                facts = add_filing(conn, filing)
                conn.commit()  # A Filing is stored whole or not at all.
                state = f"added with {facts:,} facts" if facts else "already stored"
                print(f"{ticker} {filing.filing_year}: {state}")
