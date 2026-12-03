# Benchmarks

_No results yet. Every result must state its environment and method._

## Environment

| Item | Value |
|---|---|
| Cluster / nodes | |
| vCPU / RAM per worker | |
| Database | |
| Region | |
| Date | |

## Datasets

- `scripts/gen_sample_docs.py` → 1,000 documents (70% text PDFs of 1–30 pages, 30% scanned images)
- Search evaluation set: 20 queries with expected documents

## Scenarios

1. Ingestion throughput at 1, 2, 4, 8 workers
2. Search latency at 50 req/s for 5 minutes (k6 constant-arrival-rate)
3. Chaos: delete half the workers during ingestion
4. Search quality: recall@10 for keyword, semantic, hybrid

## Results

_Pending._
