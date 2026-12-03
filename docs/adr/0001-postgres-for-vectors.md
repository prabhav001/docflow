# ADR-0001: PostgreSQL + pgvector instead of a separate vector database

- **Status:** accepted
- **Date:** 2026-12-03

## Context

DocFlow stores document metadata, chunk text, full-text indexes and embeddings. Search must always be scoped to one workspace, and chunk writes must be atomic with the document's status change.

## Decision

Use PostgreSQL 16 with the pgvector extension (HNSW index, cosine distance) for embeddings, and a generated `tsvector` column with a GIN index for keyword search.

## Alternatives considered

| Option | Pros | Cons |
|---|---|---|
| Pinecone / managed vector DB | Scales to billions of vectors, managed | Second store to keep consistent, cost, no transactions with metadata |
| Elasticsearch / OpenSearch | Strong keyword search, kNN support | Heavy to run, second source of truth |
| Qdrant / Weaviate self-hosted | Fast, good filtering | Another stateful service to operate |
| **pgvector** | One transactional store, SQL filtering by workspace, simple ops | Lower ceiling at very large scale |

## Consequences

- Chunks, embeddings and document status change in a single transaction.
- Filtered HNSW scans can under-return; use pgvector iterative index scans (0.8+).
- Revisit when chunks reach tens of millions or search p95 misses its target.
