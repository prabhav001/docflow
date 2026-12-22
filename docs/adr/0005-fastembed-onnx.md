# ADR-0005: fastembed (ONNX) instead of sentence-transformers

- **Status:** accepted
- **Date:** 2026-12-23

## Context

The API embeds queries and the workers embed chunks, both on CPU. `sentence-transformers` brings PyTorch, which adds gigabytes to each image.

## Decision

Run `all-MiniLM-L6-v2` (384 dimensions) through `fastembed` on ONNX Runtime, with the model baked into both images. The code lives in `contracts/` so both sides always use the same model.

## Alternatives considered

| Option | Pros | Cons |
|---|---|---|
| sentence-transformers + PyTorch | Widest model choice | Very large images, slow cold start |
| Hosted embedding API | No model to ship | Cost, network dependency, documents leave the system |
| **fastembed** | Small, CPU friendly | Smaller model catalogue |

## Consequences

- Unit and integration tests use a hashing embedder that needs no download. It is **not semantic**; search quality is only ever measured with the real model.
- Changing the model means re-embedding every chunk.
