-- Runs once, when the database volume is first created. After changing this file, run
-- `docker compose down -v` (which deletes all data) and `docker compose up -d --wait`.
--
-- filings_owner  creates tables and writes data (ingest)
-- filings_app    answers questions: reads `filings`, has no access to `xbrl`
-- filings_eval   scores answers: reads both
-- Why they are separate: docs/adr/0002-xbrl-scores-but-never-answers.md

\getenv app_password APP_DB_PASSWORD
\getenv eval_password EVAL_DB_PASSWORD

CREATE EXTENSION vector;

CREATE ROLE filings_app LOGIN PASSWORD :'app_password';
CREATE ROLE filings_eval LOGIN PASSWORD :'eval_password';

CREATE SCHEMA filings;
CREATE SCHEMA xbrl;

GRANT USAGE ON SCHEMA filings TO filings_app, filings_eval;
GRANT USAGE ON SCHEMA xbrl TO filings_eval;

-- Applies to tables that filings_owner creates later.
ALTER DEFAULT PRIVILEGES IN SCHEMA filings GRANT SELECT ON TABLES TO filings_app, filings_eval;
ALTER DEFAULT PRIVILEGES IN SCHEMA xbrl GRANT SELECT ON TABLES TO filings_eval;
