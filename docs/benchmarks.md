# Benchmarks

A result appears here only with its environment and method. Throughput, latency and chaos numbers need a real deployment and **have not been measured**.

## Search quality

40 short synthetic documents and 20 queries (`scripts/sample_content.py`), run with `make eval`. A set this small compares the modes; it says nothing about quality on real data.

Measured in GitHub Actions (`ubuntu-latest`, Compose stack, `all-MiniLM-L6-v2`), 23 December 2026, [run 51141599044](https://github.com/prabhav001/docflow/actions/runs/51141599044):

| Mode | recall@1 | recall@3 | recall@10 | MRR@10 |
|---|---|---|---|---|
| keyword | 0.20 | 0.20 | 0.20 | 0.20 |
| semantic | 0.90 | 1.00 | 1.00 | 0.95 |
| hybrid | 0.95 | 1.00 | 1.00 | 0.97 |

How to read it:

- Keyword search scores low because `websearch_to_tsquery` requires every word of a query, and most queries here are paraphrases. It suits codes and exact phrases.
- Hybrid beats semantic at recall@1 by one query in 20, which is too small a difference to mean much.
- The author of the queries also wrote the documents, so treat these as a sanity check, not a benchmark.

## Not measured yet

| Scenario | Method |
|---|---|
| Ingestion throughput at 1, 2, 4, 8 workers | `gen_sample_docs.py` (1,000 documents, 30% scanned), then `bench_ingest.py` |
| Search latency at 50 req/s for 5 minutes | `make loadtest` |
| Half the workers killed during ingestion | Delete pods mid-run; check no document is lost or duplicated |

Record for each: nodes, vCPU and RAM per worker, database size, region and date.
