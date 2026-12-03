# Architecture

## Components

| Component | Runs as | Talks to |
|---|---|---|
| Web (React) | Static site (nginx) | API over REST |
| API (FastAPI) | Stateless containers, horizontally scaled | PostgreSQL, S3 (signing only) |
| Outbox relay | 1–2 containers | PostgreSQL, SQS |
| Workers | Containers autoscaled by KEDA on queue depth | SQS, S3, PostgreSQL |
| PostgreSQL + pgvector | Managed or operator-run | – |
| S3 / MinIO | Managed object storage | – |
| SQS / ElasticMQ | Managed queue with DLQ | – |

## Upload and processing flow

1. Client calls `POST /v1/uploads`; API validates, creates a `PENDING_UPLOAD` document and returns a pre-signed POST.
2. Client uploads the file directly to S3.
3. Client calls `POST /v1/uploads/{id}/complete`; API verifies the object and, in one transaction, sets `QUEUED` and inserts an outbox row.
4. Relay publishes outbox rows to SQS (`FOR UPDATE SKIP LOCKED`, at-least-once).
5. A worker claims the document with a lease, runs extract → OCR → chunk → embed, and stores chunks + sets `READY` in one transaction guarded by the lease (fencing).

## Search flow

`GET /v1/search` embeds the query, runs keyword (tsvector) and semantic (pgvector HNSW) searches scoped to the caller's workspace, and merges them with Reciprocal Rank Fusion (k = 60).

## Diagram

Add `docs/img/architecture.png` (export from the build guide's diagram).
