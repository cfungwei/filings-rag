# filings-rag

Answers plain-English questions about US companies' annual reports (SEC 10-K filings), with citations to the filing, section and table. Its numeric answers are checked against the XBRL figures the companies file with the SEC.

**Status:** Phase 0, setup. It does not answer questions yet.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker.

```
uv sync
docker compose up -d --wait
uv run pytest
```

`docker compose down` stops the database and keeps its data. Adding `-v` deletes the data too.

## Read more

- [Plan](docs/PLAN.md): scope, evaluation and phases
- [Glossary](CONTEXT.md): what the terms mean
- [Decisions](docs/adr/): why it is built this way

It states facts from filings and is not investment advice.
