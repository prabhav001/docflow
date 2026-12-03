<div align="center">

# 📄 DocFlow

### Upload thousands of documents. Search them by keyword *or* meaning — in minutes.

[![CI](https://github.com/prabhav001/docflow/actions/workflows/ci.yml/badge.svg)](https://github.com/prabhav001/docflow/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Status](https://img.shields.io/badge/status-phase%200%20complete-orange)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![AWS](https://img.shields.io/badge/S3_·_SQS-232F3E?logo=amazonwebservices&logoColor=white)
![React](https://img.shields.io/badge/React_+_TS-20232A?logo=react&logoColor=61DAFB)
![Kubernetes](https://img.shields.io/badge/Kubernetes_·_KEDA-326CE5?logo=kubernetes&logoColor=white)

**[Architecture](docs/architecture.md)** · **[Design decisions](docs/adr)** · **[Runbook](docs/runbook.md)** · **[Benchmarks](docs/benchmarks.md)** · **Live demo:** _coming soon_

</div>

<!-- ![DocFlow demo](docs/img/demo.gif) -->

> [!NOTE]
> 🚧 **Under active development.** Phase 0 (skeleton, Docker Compose, CI) is done. See the [roadmap](#-roadmap).

---

## ✨ What it does

| | |
|---|---|
| ⚡ **Direct-to-S3 bulk upload** | PDFs and images go straight to object storage through pre-signed URLs, so file bytes never pass through the API |
| 🧠 **Distributed processing** | Text extraction, OCR for scanned pages, chunking and embeddings, run by autoscaled workers |
| 🔎 **Hybrid search** | PostgreSQL full-text + pgvector semantic search, merged with Reciprocal Rank Fusion, with highlighted snippets and page numbers |
| 🏢 **Multi-tenant** | Workspaces with members, roles, per-workspace quotas and rate limits |
| 🛡️ **Never loses a job** | Transactional outbox, at-least-once delivery, idempotent workers, retries and a dead-letter queue |

## 🏗️ Architecture

```mermaid
flowchart LR
    U([👤 Browser]) -- "1 · request upload" --> API[FastAPI API]
    U -- "2 · PUT file (pre-signed URL)" --> S3[(S3 / MinIO)]
    API -- "job + outbox row<br/>one transaction" --> PG[(PostgreSQL<br/>+ pgvector)]
    R[Outbox relay] -- polls --> PG
    R -- publish --> Q[[SQS queue]]
    Q -. after 5 failed receives .-> DLQ[[Dead-letter queue]]
    Q --> W[Workers ×N<br/>autoscaled by KEDA]
    W -- read file --> S3
    W -- "extract → OCR → chunk → embed" --> PG
    U -- "hybrid search" --> API
```

| Component | Responsibility |
|---|---|
| [`api/`](api) | FastAPI: auth, uploads (pre-signed URLs), documents, search |
| [`api/app/outbox`](api/app/outbox) | Relay that publishes committed jobs to the queue (transactional outbox) |
| [`worker/`](worker) | Idempotent consumers: extract → OCR → chunk → embed → store |
| [`contracts/`](contracts) | Shared queue message schemas, imported by both the API and the workers so they can't drift |
| [`web/`](web) | React + TypeScript UI |
| [`deploy/helm`](deploy/helm) | Helm chart, incl. KEDA autoscaling on queue depth |

### Document lifecycle

```mermaid
stateDiagram-v2
    direction LR
    [*] --> PENDING_UPLOAD
    PENDING_UPLOAD --> QUEUED: upload confirmed
    QUEUED --> PROCESSING: worker claims lease
    PROCESSING --> READY
    PROCESSING --> QUEUED: transient error (retry)
    PROCESSING --> FAILED: 5 attempts → DLQ
    READY --> [*]
```

- 🔒 The API writes the job and an outbox row in **one transaction**. The relay publishes it, so a crash between commit and publish can't lose a job.
- 🔁 Delivery is **at-least-once**. Workers claim documents with a lease and replace chunks atomically, so duplicate messages are harmless.
- ☠️ Transient errors retry via the visibility timeout. After 5 receives, a message moves to the **DLQ** and raises an alert.

## 🧰 Tech stack

| Layer | Choice |
|---|---|
| **API** | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 (async) · Alembic |
| **Data** | PostgreSQL 16 + pgvector (metadata, full-text *and* vectors in one store) |
| **Storage & queue** | Amazon S3 · Amazon SQS (MinIO + ElasticMQ locally) |
| **Processing** | PyMuPDF · Tesseract · sentence-transformers `all-MiniLM-L6-v2` (384-dim) |
| **Auth** | JWT access tokens + rotating refresh tokens · argon2 |
| **Frontend** | React · TypeScript · Vite · TanStack Query |
| **Observability** | structlog · Prometheus · OpenTelemetry |
| **Testing** | pytest · Testcontainers · Schemathesis · k6 |
| **Delivery** | Docker · Helm · KEDA · Argo CD via [platform-infra](https://github.com/prabhav001/platform-infra) |

## 🚀 Quick start

**Requirements:** Docker + Compose v2, `make`.

```bash
git clone https://github.com/prabhav001/docflow && cd docflow
cp .env.example .env      # set JWT_SECRET: openssl rand -hex 32
make up                   # Postgres, MinIO, ElasticMQ, migrations, API, relay, 2 workers, web
```

| URL | What |
|---|---|
| http://localhost:5173 | 🖥️ Web app |
| http://localhost:8000/docs | 📘 API docs (OpenAPI) |
| http://localhost:8000/readyz | ✅ Readiness check |
| http://localhost:9001 | 🪣 MinIO console (`minioadmin` / `minioadmin`) |

<details>
<summary><b>🛠️ Developing without Docker</b></summary>

<br/>

**Requirements:** Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22 + pnpm.

```bash
make test      # api + worker (pytest) and web (vitest)
make lint      # ruff, mypy, oxlint, tsc
```

</details>

<details>
<summary><b>⚙️ Configuration</b></summary>

<br/>

All configuration comes from environment variables. [`.env.example`](.env.example) lists every one.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://docflow:docflow@localhost:5432/docflow` | Postgres connection |
| `S3_ENDPOINT_URL` | – | MinIO URL locally; leave empty on AWS |
| `S3_BUCKET` | `docflow-local` | Upload bucket |
| `QUEUE_URL` | `http://localhost:9324/000000000000/docflow-jobs` | SQS queue URL |
| `JWT_SECRET` | *(required)* | Signing key for access tokens |
| `MAX_UPLOAD_MB` | `50` | Per-file size limit |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |

</details>

## 📡 API overview

| Method | Path | Purpose | Status |
|---|---|---|:---:|
| `GET` | `/healthz` · `/readyz` · `/metrics` | Probes and Prometheus metrics | ✅ |
| `POST` | `/v1/auth/register` · `/login` · `/refresh` | Auth | Phase 2 |
| `POST` | `/v1/uploads` | Create document + pre-signed upload URL | Phase 3 |
| `POST` | `/v1/uploads/{id}/complete` | Confirm upload, enqueue processing | Phase 3 |
| `GET` | `/v1/documents` · `/v1/documents/{id}` | List and inspect documents | Phase 3 |
| `GET` | `/v1/search?q=&mode=hybrid` | Keyword, semantic or hybrid search | Phase 6 |

## 📊 Benchmarks

> Not measured yet. Results will only appear here once measured. Method: [docs/benchmarks.md](docs/benchmarks.md).

| Scenario | Workers | Result |
|---|:---:|:---:|
| Ingestion throughput (1,000 mixed PDFs) | 1 / 2 / 4 / 8 | _pending_ |
| Search latency, 50 req/s for 5 min | – | _pending_ |
| Worker crash mid-run | 4 → 2 | _pending_ |

## 🗺️ Roadmap

- [x] **Phase 0:** skeleton, Compose, CI
- [ ] **Phase 1:** data model + migrations
- [ ] **Phase 2:** auth + workspaces
- [ ] **Phase 3:** upload flow
- [ ] **Phase 4:** transactional outbox + relay
- [ ] **Phase 5:** worker pipeline
- [ ] **Phase 6:** hybrid search
- [ ] **Phase 7:** frontend
- [ ] **Phase 8:** observability
- [ ] **Phase 9:** Kubernetes deployment
- [ ] ✨ **Stretch:** "Ask" endpoint with cited answers (RAG)

## 📁 Project structure

```text
docflow/
├── api/            FastAPI service, outbox relay, Alembic migrations
├── worker/         Queue consumers and the processing pipeline
├── contracts/      Shared message schemas
├── web/            React + TypeScript frontend
├── deploy/         Docker Compose and Helm chart
├── loadtest/       k6 scenarios
├── scripts/        Seed and sample-data generators
└── docs/           Architecture, ADRs, threat model, runbook, benchmarks
```

## 🔗 Related repos

| Repo | What |
|---|---|
| [ticketing](https://github.com/prabhav001/ticketing) | Flash-sale event booking that never sells a seat twice |
| [platform-infra](https://github.com/prabhav001/platform-infra) | Terraform, Kubernetes, observability and recovery for both apps |
| [gitops](https://github.com/prabhav001/gitops) | Desired cluster state, synced by Argo CD |

## 📜 License

[MIT](LICENSE)
