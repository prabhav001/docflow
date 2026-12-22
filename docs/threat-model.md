# Threat model

## Assets

- Uploaded documents and their extracted text
- Credentials and tokens
- Workspace membership (who can see what)

## Data flow and trust boundaries

```mermaid
flowchart LR
    subgraph Internet
      B([Browser])
    end
    subgraph Cluster
      API[API]
      R[Relay]
      W[Worker: parses untrusted files]
    end
    subgraph Data
      PG[(PostgreSQL)]
      S3[(Object storage)]
      Q[[Queue]]
    end
    B -- TLS --> API
    B -- pre-signed POST --> S3
    API --> PG
    API --> S3
    R --> PG
    R --> Q
    Q --> W
    W --> S3
    W --> PG
```

## STRIDE

| Threat | Example | Mitigation | Remaining risk |
|---|---|---|---|
| Spoofing | Stolen token | 15-minute access token held in memory; rotating refresh token in an httpOnly, SameSite=Strict cookie; reuse revokes the family; argon2 | An access token stays valid until it expires |
| Spoofing | Password guessing | Per-client rate limit on auth endpoints | Limit is per replica; no account lockout |
| Tampering | Swapping the uploaded file | Pre-signed POST fixes key, type and size; worker verifies SHA-256 and magic bytes | – |
| Tampering | Forged `X-Workspace-Id` | Checked against membership on every request; non-members get 404 | – |
| Repudiation | Who deleted a document? | Structured logs with request id | No dedicated audit log |
| Information disclosure | Cross-tenant search | Every query filtered by workspace; cross-tenant tests | No database row-level security as a second layer |
| Information disclosure | Script in document text | Snippets are structured parts, rendered as text; CSP allows scripts from own origin only | – |
| Denial of service | PDF or image bomb | 50 MB, 500-page and 40-megapixel limits; deadline checked between steps; container memory limit | A single slow page is bounded only by the OCR timeout |
| Denial of service | Upload flooding | Per-workspace storage quota; search rate limit | No per-user upload rate limit |
| Elevation of privilege | Malicious file exploits a parser | Non-root, read-only root filesystem, no capabilities, no service-account token | Workers hold database and storage credentials; no sandbox per document |

## Secrets

No secrets in the repository or the images. Kubernetes reads them from a Secret created outside the chart; `gitleaks` runs in pre-commit and CI. The API refuses the built-in development JWT secret outside `local` and `test`.
