# ADR-0004: Hybrid search with Reciprocal Rank Fusion

- **Status:** accepted
- **Date:** 2026-12-23

## Context

Keyword ranks (`ts_rank_cd`) and cosine distances are on unrelated scales. Both searches must be limited to one workspace.

## Decision

Take the top 50 from each and merge by rank: `score = Σ 1 / (60 + rank)`. Both run in one SQL statement. For the vector side, set `hnsw.iterative_scan = relaxed_order` so the workspace filter cannot leave the HNSW scan short of results. This needs pgvector 0.8 or newer.

## Alternatives considered

| Option | Pros | Cons |
|---|---|---|
| Weighted sum of normalised scores | Tunable | Weights need labelled data and drift with the corpus |
| Cross-encoder re-ranking | Better ordering | A second model in the request path |
| **RRF** | No tuning, a few lines of SQL | Ignores how confident each ranking was |

## Consequences

- `scripts/evaluate_search.py` compares the three modes on the same data.
- Revisit with a partial index or partitioning if one database holds many large workspaces.
