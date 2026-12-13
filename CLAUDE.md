# filings-rag

Read `docs/PLAN.md` for the current phase, `CONTEXT.md` for terms and `docs/adr/` for decisions. Use the glossary's terms in code, docs and commits.

## Commands

- `docker compose up -d --wait`: start the database, which the tests need
- `uv run pytest`, and `uv run pytest -m corpus` after changing the parser (needs the downloaded Filings)
- `uv run --env-file .env ingest`: download and load whatever is missing. Add `--rebuild-chunks` after changing the parser or chunker
- `uv run ruff check` and `uv run ruff format`

## Rules

- Work one phase at a time. Finish the deliverable, run tests and lint, report the results, then wait for approval.
- The owner writes the Gold set and the first version of the retrieval and metrics code. Review those; don't write them. `docs/PLAN.md` says who does what in each phase.
- Don't tune retrieval before the Gold set is committed.
- Answering code connects with `connect("app")` only, so it cannot read XBRL facts (ADR 0002).
- Never train on the Gold set or on companies in the Corpus or the Numeric set (ADR 0006).
- Don't add a paid service or API call without asking (ADR 0004).
- The contact for SEC requests comes from an environment variable. Never commit it.
