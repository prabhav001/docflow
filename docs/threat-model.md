# Threat model

_To be completed in Phase 3 (uploads) and revisited in Phase 9._

## Assets

- Uploaded documents and their extracted text
- User credentials and tokens
- Workspace membership (who can see what)

## Trust boundaries

1. Browser ↔ API (public internet)
2. Browser ↔ S3 (pre-signed URLs)
3. API / workers ↔ PostgreSQL, SQS, S3 (private network)
4. Worker ↔ untrusted file content (parsers, OCR)

## STRIDE

| Threat | Example | Mitigation |
|---|---|---|
| Spoofing | Stolen access token | Short-lived JWT, refresh rotation with reuse detection |
| Tampering | Client sends another workspace id | Workspace taken from membership, never from the request |
| Repudiation | Who deleted a document? | Audit fields and structured logs with request id |
| Information disclosure | Cross-tenant search results | Every query scoped by workspace; cross-tenant tests |
| Denial of service | PDF bomb, huge uploads | Size limit in S3 policy, page cap, per-document timeout, quotas |
| Elevation of privilege | Malicious file exploits a parser | Non-root, read-only worker containers; no shell-outs with user input |
