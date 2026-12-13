-- Run by `ingest` as filings_owner. Who can read each schema: db/init/001_roles_and_schemas.sql

CREATE TABLE IF NOT EXISTS filings.filing (
    accession   text PRIMARY KEY,           -- EDGAR's identifier for the Filing
    ticker      text NOT NULL,
    filing_year integer NOT NULL,           -- the fiscal year, as the company names it
    period_end  date NOT NULL,              -- the last day of that fiscal year
    filed       date NOT NULL,
    url         text NOT NULL,
    UNIQUE (ticker, filing_year)
);

-- Company-wide figures have empty dimensions. Others are broken down, for example by
-- {"srt:ProductOrServiceAxis": "aapl:IPhoneMember"}.
CREATE TABLE IF NOT EXISTS xbrl.fact (
    accession    text NOT NULL REFERENCES filings.filing ON DELETE CASCADE,
    concept      text NOT NULL,
    dimensions   jsonb NOT NULL,
    unit         text NOT NULL,
    period_start date,                      -- null for a balance on a single date
    period_end   date NOT NULL,
    value        numeric NOT NULL,
    decimals     integer,                   -- -6 is rounded to the nearest million, null is exact
    UNIQUE NULLS NOT DISTINCT (accession, concept, dimensions, unit, period_start, period_end)
);
