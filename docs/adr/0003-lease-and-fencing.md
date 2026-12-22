# ADR-0003: Lease-based claims with fencing tokens

- **Status:** accepted
- **Date:** 2026-12-23

## Context

SQS delivers at least once (ADR-0002). Two workers can receive the same job, and a worker can die or stall halfway through a document.

## Decision

A worker claims a document with a single conditional `UPDATE` that sets a unique owner token and an expiry. A heartbeat extends both the lease and the message visibility. Every later write is conditional on still holding the token, and chunks are replaced in one transaction that locks the document row first.

## Alternatives considered

| Option | Pros | Cons |
|---|---|---|
| Rely on visibility timeout alone | No extra columns | A slow worker and its replacement both write |
| SQS FIFO deduplication | Fewer duplicates | 5-minute window only; does not cover crashes |
| Advisory lock held during processing | Simple | Ties a database connection to a minutes-long job |
| **Lease + fencing** | Covers duplicates, crashes and stalls; visible in SQL | Takeover waits for the lease to expire (5 minutes) |

## Consequences

- Duplicate and concurrent deliveries are harmless; this is covered by integration tests.
- One worker receives one message at a time, so prefetched messages do not use up receive counts while waiting.
- The relay reaps documents whose worker died on every attempt, so nothing stays `PROCESSING` forever.
