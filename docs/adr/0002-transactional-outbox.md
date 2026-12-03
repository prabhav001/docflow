# ADR-0002: Transactional outbox for job dispatch

- **Status:** accepted
- **Date:** 2026-12-03

## Context

When an upload completes, the API must both update the database and enqueue a processing job. Doing both directly is a dual write: a crash between the commit and the send loses the job, and sending first can enqueue a job for a document that was never committed.

## Decision

The API inserts an `outbox` row in the same transaction as the status change. A separate relay process reads unpublished rows with `FOR UPDATE SKIP LOCKED`, sends them to SQS and marks them published.

## Alternatives considered

| Option | Pros | Cons |
|---|---|---|
| Send to SQS inside the request | Simple | Lost or phantom jobs on crash |
| S3 event notifications | No relay needed | Fires before validation; harder to test locally |
| CDC (Debezium) | No polling | Heavy infrastructure for this scale |
| **Outbox + relay** | Atomic with DB state, easy to test | At-least-once: consumers must be idempotent |

## Consequences

- Messages can be delivered more than once; workers use a lease claim and replace chunks atomically.
- Metrics `outbox_unpublished_rows` and `outbox_lag_seconds` become alertable signals.
