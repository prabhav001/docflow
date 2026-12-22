# Scripts

All use only the standard library plus PyMuPDF and Pillow, which the worker image
already has, so `make` runs them inside Compose.

| Script | Run with | Purpose |
|---|---|---|
| `seed.py` | `make seed` | Demo account and 50 sample documents (40 PDFs, 10 scanned images) |
| `smoke.py` | `make smoke` | End-to-end check of a running stack |
| `evaluate_search.py` | `make eval` | recall@k and MRR for keyword, semantic and hybrid search |
| `gen_sample_docs.py` | `python gen_sample_docs.py --out DIR` | 1,000-document benchmark dataset |
| `bench_ingest.py` | `python bench_ingest.py DIR` | Ingestion throughput and latency |
