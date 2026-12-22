# Architecture

## Components

| Component | Runs as | Talks to |
|---|---|---|
| Web (React) | Static files in nginx | API over REST; object storage for uploads |
| API (FastAPI) | Stateless, 2+ replicas | PostgreSQL; S3 (signing, size check, delete) |
| Outbox relay | 1–2 replicas | PostgreSQL, SQS |
| Workers | Scaled by KEDA on queue depth | SQS, S3, PostgreSQL |
| Cleanup | Daily CronJob | PostgreSQL, S3 |
| PostgreSQL 16 + pgvector | Managed or operator-run | – |

## Upload and processing

1. `POST /v1/uploads` validates type, size and quota, creates a `PENDING_UPLOAD` document and returns a pre-signed POST. Identical content (SHA-256) in the same workspace returns the existing document.
2. The browser uploads straight to object storage.
3. `POST /v1/uploads/{id}/complete` checks the object and, in one transaction, sets `QUEUED` and writes an outbox row ([ADR-0002](adr/0002-transactional-outbox.md)).
4. The relay publishes outbox rows to SQS with `FOR UPDATE SKIP LOCKED`.
5. A worker claims the document ([ADR-0003](adr/0003-lease-and-fencing.md)), verifies type and checksum, extracts text (OCR for scanned pages), chunks, embeds, and writes chunks plus `READY` in one fenced transaction.

| Failure | What happens |
|---|---|
| Bad file (corrupt, encrypted, too large) | `FAILED` with a reason, no retry |
| Transient error | Back to `QUEUED`, retried with growing delay |
| Five failed attempts | `FAILED`, message moves to the dead-letter queue |
| Worker killed | Lease and visibility expire; another worker takes over |
| Queue unavailable | Outbox rows wait; `outbox_lag_seconds` rises and alerts |

## Search

`GET /v1/search` runs keyword (`tsvector` + GIN) and semantic (pgvector HNSW) search inside the caller's workspace and merges them ([ADR-0004](adr/0004-hybrid-search-rrf.md)). Snippets are returned as structured parts, never as HTML.

## Observability

- JSON logs with `request_id`, `document_id`, `workspace_id` and `trace_id`.
- Prometheus metrics: API on `:8000/metrics`, relay and workers on `:9100`.
- OpenTelemetry traces when `OTEL_EXPORTER_OTLP_ENDPOINT` is set; the trace context travels inside the queue message.
- `make observe` starts Prometheus and Grafana with the dashboard and [alert rules](../deploy/observability/alerts.yml).
