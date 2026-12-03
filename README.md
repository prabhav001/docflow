# DocFlow

> Upload thousands of documents. Search them by keyword or meaning in minutes.

[![CI](https://github.com/prabhav001/docflow/actions/workflows/ci.yml/badge.svg)](https://github.com/prabhav001/docflow/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

**Status:** 🚧 under active development — Phase 0 (skeleton, Compose, CI) complete.
**Live demo:** _coming soon_ · **Architecture:** [docs/architecture.md](docs/architecture.md)

<!-- ![DocFlow demo](docs/img/demo.gif) -->

## What it does

- Bulk upload of PDFs and images, straight to object storage (files never pass through the API)
- Distributed processing: text extraction, OCR for scanned pages, chunking, embeddings
- Hybrid search: PostgreSQL full-text + pgvector semantic search, merged with Reciprocal Rank Fusion
- Multi-tenant workspaces with per-workspace quotas and rate limits
- Live processing status, automatic retries, dead-letter queue

## Architecture

<!-- ![Architecture](docs/img/architecture.png) -->

| Component | Responsibility |
|---|---|
| `api/` | FastAPI: auth, uploads (pre-signed URLs), documents, search |
| `api/app/outbox` | Relay that publishes committed jobs to the queue (transactional outbox) |
| `worker/` | Idempotent consumers: extract → OCR → chunk → embed → store |
| `contracts/` | Shared queue message schemas used by the API and workers |
| `web/` | React + TypeScript UI |
| `deploy/helm` | Helm chart incl. KEDA autoscaling on queue depth |

Key design decisions are recorded in [docs/adr](docs/adr).

## Tech stack

Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL 16 + pgvector · Amazon SQS · Amazon S3 · sentence-transformers · Tesseract · React + TypeScript · Docker · Kubernetes · Helm · KEDA · Prometheus · OpenTelemetry

## Quick start

Requirements: Docker + Compose v2, make.

```bash
git clone https://github.com/prabhav001/docflow && cd docflow
cp .env.example .env
make up        # Postgres, MinIO, ElasticMQ, migrations, API, relay, 2 workers, web
```

| URL | What |
|---|---|
| http://localhost:5173 | Web app |
| http://localhost:8000/docs | API docs (OpenAPI) |
| http://localhost:8000/readyz | Readiness check |
| http://localhost:9001 | MinIO console (`minioadmin` / `minioadmin`) |

### Developing without Docker

Requirements: Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22 + pnpm.

```bash
make test      # api + worker (pytest) and web (vitest)
make lint      # ruff, mypy, oxlint, tsc
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://docflow:docflow@localhost:5432/docflow` | Postgres connection |
| `S3_ENDPOINT_URL` | – | MinIO URL locally; leave empty on AWS |
| `S3_BUCKET` | `docflow-local` | Upload bucket |
| `QUEUE_URL` | `http://localhost:9324/000000000000/docflow-jobs` | SQS queue URL |
| `JWT_SECRET` | *(required)* | Signing key for access tokens |
| `MAX_UPLOAD_MB` | `50` | Per-file size limit |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |

## API overview

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/healthz`, `/readyz`, `/metrics` | Probes and Prometheus metrics | ✅ |
| POST | `/v1/auth/register`, `/v1/auth/login`, `/v1/auth/refresh` | Auth | Phase 2 |
| POST | `/v1/uploads` | Create document + pre-signed upload URL | Phase 3 |
| POST | `/v1/uploads/{id}/complete` | Confirm upload, enqueue processing | Phase 3 |
| GET | `/v1/documents`, `/v1/documents/{id}` | List and inspect documents | Phase 3 |
| GET | `/v1/search?q=&mode=hybrid` | Keyword, semantic or hybrid search | Phase 6 |

## How processing works

`PENDING_UPLOAD → QUEUED → PROCESSING → READY | FAILED`

- The API writes the job and an outbox row in **one transaction**; the relay publishes it, so a crash can never lose a job.
- Delivery is **at-least-once**; workers claim documents with a lease and replace chunks atomically, so duplicates are harmless.
- Transient errors retry via visibility timeout; after 5 receives a message goes to the **DLQ** and raises an alert.

## Benchmarks

Not measured yet. Method and results will live in [docs/benchmarks.md](docs/benchmarks.md).

| Scenario | Workers | Result |
|---|---|---|
| Ingestion throughput (1,000 mixed PDFs) | 1 / 2 / 4 / 8 | _pending_ |
| Search latency, 50 req/s for 5 min | – | _pending_ |
| Worker crash mid-run | 4 → 2 | _pending_ |

## Roadmap

- [x] Phase 0 — skeleton, Compose, CI
- [ ] Phase 1 — data model + migrations
- [ ] Phase 2 — auth + workspaces
- [ ] Phase 3 — upload flow
- [ ] Phase 4 — transactional outbox + relay
- [ ] Phase 5 — worker pipeline
- [ ] Phase 6 — hybrid search
- [ ] Phase 7 — frontend
- [ ] Phase 8 — observability
- [ ] Phase 9 — Kubernetes deployment
- [ ] Stretch — "Ask" endpoint with cited answers (RAG)

## Project structure

```text
api/            FastAPI service + outbox relay + Alembic migrations
worker/         Queue consumers and the processing pipeline
contracts/      Shared message schemas
web/            React + TypeScript frontend
deploy/         Docker Compose and Helm chart
loadtest/       k6 scenarios
scripts/        Seed and sample-data generators
docs/           Architecture, ADRs, threat model, runbook, benchmarks
```

## License

MIT
