# Runbook

_Filled in during Phases 8–9. One section per alert._

## Documents stuck in QUEUED

1. Check relay logs and `outbox_lag_seconds`.
2. Check queue depth and worker replica count (KEDA).
3. Check worker logs for repeated errors on the same `document_id`.

## DLQ not empty

1. Inspect messages in the DLQ; find the `document_id`.
2. Reproduce locally with the same file if possible.
3. Fix, then redrive the DLQ back to the main queue.
