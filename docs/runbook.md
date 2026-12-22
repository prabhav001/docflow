# Runbook

One section per alert in [`deploy/observability/alerts.yml`](../deploy/observability/alerts.yml). Commands are for Compose (`make logs`); on Kubernetes use `kubectl logs deploy/docflow-<component>`.

## DeadLetterQueueNotEmpty

1. Find the `document_id` in the dead-letter message, or in worker logs with `"outcome": "exhausted"`.
2. Read its attempts: `GET /v1/documents/{id}` or the `processing_attempts` table.
3. Fix the cause. Then either use **Retry** in the UI and purge the message, or redrive the dead-letter queue (a redriven message for a `FAILED` document is dropped as a duplicate, so retry the document instead).

## OutboxLagHigh

Uploads are confirmed but not reaching the queue.

1. Is the relay running? Look for `relay.send_failed` or `relay.iteration_failed`.
2. Check the queue URL and the relay's `sqs:SendMessage` permission.
3. Nothing is lost: rows stay unpublished and go out once the relay recovers.

## QueueBacklog

1. Check worker replica count and KEDA (`kubectl describe scaledobject`).
2. Check `processing_duration_seconds` by step. OCR dominates for scanned documents.
3. Raise `worker.maxReplicas` if the database has spare connections (each worker uses up to 4).

## ApiErrorRateHigh

1. Find `request.unhandled_error` in API logs; the response carried the same `request_id`.
2. Check `/readyz` and the database connection count.
3. Roll back with `helm rollback` if it started with a release. Migrations are not reverted automatically.

## Documents stuck in QUEUED

1. `outbox_lag_seconds` high → see OutboxLagHigh.
2. Queue has messages but none are handled → are workers running?
3. The same `document_id` repeating with `"outcome": "retry"` → read the logged error.

## Documents stuck in PROCESSING

A live worker heartbeats every minute. If it died, another takes over after the lease expires (5 minutes). The relay fails documents that used all attempts and whose lease is long expired.
