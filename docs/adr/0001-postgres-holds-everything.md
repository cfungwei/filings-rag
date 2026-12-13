---
status: accepted
---

# One Postgres database holds vectors, keywords, metadata and XBRL facts

Chunks, their embeddings (pgvector), the full-text index, Filing metadata and XBRL facts all live in one Postgres database, started with Docker Compose. Hybrid search and filters on company or Filing year then run in one query, and there is one service to operate. The Corpus is 30 Filings, far below the scale where a dedicated vector database would pay for itself.

## Considered Options

- **Qdrant**: strong vector search and filtering, but keyword data, metadata and XBRL facts would still need a second store kept in sync.
- **Chroma**: quickest to start, but a weaker fit for the relational XBRL data and for role-based access (ADR 0002).

## Consequences

- Postgres full-text ranking is not BM25. If keyword search scores poorly in Phase 4, that is a likely cause and a BM25 extension is the first thing to try.
- Changing the embedding model can change the vector dimension, which means rebuilding the column and its index.
