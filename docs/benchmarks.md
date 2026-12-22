# Benchmarks

A result appears here only with its environment and method. Throughput, latency and chaos numbers need a real deployment and **have not been measured**.

## Search quality

40 short synthetic documents and 20 queries (`scripts/sample_content.py`), run with `make eval`. A set this small compares the modes; it says nothing about quality on real data.

_No result recorded yet._

## Not measured yet

| Scenario | Method |
|---|---|
| Ingestion throughput at 1, 2, 4, 8 workers | `gen_sample_docs.py` (1,000 documents, 30% scanned), then `bench_ingest.py` |
| Search latency at 50 req/s for 5 minutes | `make loadtest` |
| Half the workers killed during ingestion | Delete pods mid-run; check no document is lost or duplicated |

Record for each: nodes, vCPU and RAM per worker, database size, region and date.
