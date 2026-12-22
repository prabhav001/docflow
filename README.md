<div align="center">

# 📄 DocFlow

### Upload thousands of documents. Search them by keyword *or* meaning — in minutes.

[![CI](https://github.com/prabhav001/docflow/actions/workflows/ci.yml/badge.svg)](https://github.com/prabhav001/docflow/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Status](https://img.shields.io/badge/status-v1%2C%20not%20yet%20deployed-orange)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![AWS](https://img.shields.io/badge/S3_·_SQS-232F3E?logo=amazonwebservices&logoColor=white)
![React](https://img.shields.io/badge/React_+_TS-20232A?logo=react&logoColor=61DAFB)
![Kubernetes](https://img.shields.io/badge/Kubernetes_·_KEDA-326CE5?logo=kubernetes&logoColor=white)

**[Architecture](docs/architecture.md)** · **[Design decisions](docs/adr)** · **[Runbook](docs/runbook.md)** · **[Benchmarks](docs/benchmarks.md)** · **[Threat model](docs/threat-model.md)**

</div>

<!-- ![DocFlow demo](docs/img/demo.gif) -->

> [!NOTE]
> The application runs end to end locally and in CI. It is not deployed anywhere, and load and failure behaviour at scale are [not measured](docs/benchmarks.md).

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
    U -- "2 · POST file (pre-signed)" --> S3[(S3 / SeaweedFS)]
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
| **Storage & queue** | Amazon S3 · Amazon SQS (SeaweedFS + ElasticMQ locally) |
| **Processing** | PyMuPDF · Tesseract · `all-MiniLM-L6-v2` on ONNX via fastembed (384-dim) |
| **Auth** | JWT access tokens + rotating refresh tokens · argon2 |
| **Frontend** | React · TypeScript · Vite · TanStack Query |
| **Observability** | structlog · Prometheus · OpenTelemetry |
| **Testing** | pytest (real PostgreSQL, moto S3/SQS) · Vitest · Playwright · Schemathesis · k6 |
| **Delivery** | Docker · Helm · KEDA · Argo CD (planned, via [platform-infra](https://github.com/prabhav001/platform-infra)) |

## 🚀 Quick start

**Requirements:** Docker + Compose v2, `make`.

```bash
git clone https://github.com/prabhav001/docflow && cd docflow
make up      # Postgres, SeaweedFS, ElasticMQ, migrations, API, relay, 2 workers, web
make seed    # demo account and 50 sample documents
```

Sign in at http://localhost:5173 as `demo@docflow.dev` / `demo-password`. The first build downloads the embedding model.

| URL | What |
|---|---|
| http://localhost:5173 | 🖥️ Web app |
| http://localhost:8000/docs | 📘 API docs (OpenAPI) |
| http://localhost:3000 | 📈 Grafana (after `make observe`) |

| Command | What |
|---|---|
| `make smoke` | End-to-end check of the running stack |
| `make eval` | Compare keyword, semantic and hybrid search |
| `make e2e` | Browser test |

<details>
<summary><b>🛠️ Tests without Docker</b></summary>

<br/>

**Requirements:** Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22 + pnpm, PostgreSQL 16 with pgvector 0.8+, Tesseract.

```bash
export TEST_DATABASE_URL=postgresql+asyncpg://docflow:docflow@localhost:5432/docflow_test
make test      # api + worker (pytest) and web (vitest); integration tests skip without the variable
make lint      # ruff, mypy, oxlint, tsc
```

</details>

<details>
<summary><b>⚙️ Configuration</b></summary>

<br/>

All configuration comes from environment variables; [`.env.example`](.env.example) lists them. `make up` needs none.

</details>

## ☸️ Deploying

The chart in [`deploy/helm/docflow`](deploy/helm/docflow) needs an existing Secret (`DATABASE_URL`, `JWT_SECRET`), an S3 bucket, an SQS queue with a dead-letter queue (`maxReceiveCount: 5`), KEDA, and PostgreSQL with pgvector 0.8+. The bucket needs a CORS rule allowing `POST` from the web origin.

```bash
helm upgrade --install docflow deploy/helm/docflow -f my-values.yaml --set image.tag=<git sha>
```

## 📡 API overview

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/v1/auth/register` · `/login` · `/refresh` · `/logout` | Sessions |
| `GET` `POST` `DELETE` | `/v1/workspaces` · `/{id}/members` | Workspaces and roles |
| `POST` | `/v1/uploads` | Create a document and a pre-signed upload |
| `POST` | `/v1/uploads/{id}/complete` | Confirm the upload and queue it |
| `GET` `DELETE` | `/v1/documents` · `/{id}` | List, inspect, delete |
| `POST` | `/v1/documents/{id}/retry` | Re-queue a failed document |
| `GET` | `/v1/search?q=&mode=hybrid` | Keyword, semantic or hybrid search |
| `GET` | `/healthz` · `/readyz` · `/metrics` | Probes and metrics |

## 📊 Benchmarks

On a 40-document synthetic set, hybrid search put the expected document first for 19 of 20 queries (semantic alone 18, keyword alone 4). That is a sanity check, not a benchmark. Ingestion throughput, search latency and crash recovery at scale are not measured yet. Results appear in [docs/benchmarks.md](docs/benchmarks.md) only once measured.

## 🗺️ Roadmap

- [x] Data model, auth, workspaces
- [x] Upload flow, transactional outbox, worker pipeline
- [x] Hybrid search and web UI
- [x] Metrics, tracing, dashboard, Helm chart with KEDA
- [ ] Deploy to a cluster with TLS, then benchmark and chaos test
- [ ] Image signing, SBOM and GitOps tag bump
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
