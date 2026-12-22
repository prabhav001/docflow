"""Text embedding shared by the API (queries) and the worker (chunks).

Both sides must use exactly the same model, otherwise distances are meaningless,
so the implementation lives next to the message contracts.
"""

import hashlib
import math
import re
from functools import lru_cache
from typing import Any, Protocol

EMBEDDING_DIM = 384
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one unit-length vector of EMBEDDING_DIM floats per input text."""
        ...


def _normalise(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0:
        # Cosine distance to a zero vector is undefined, so pick a fixed axis.
        return [1.0] + [0.0] * (len(vector) - 1)
    return [v / norm for v in vector]


class HashEmbedder:
    """Deterministic bag-of-words hashing vectors.

    Needs no model download, so unit and integration tests run offline. It only
    matches shared words and is NOT semantic: never use it to report search quality.
    """

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            digest = hashlib.blake2b(word.rstrip("s").encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
            vector[index] += 1.0 if digest[4] & 1 else -1.0
        return _normalise(vector)


class FastEmbedder:
    """all-MiniLM-L6-v2 on ONNX Runtime (CPU). See ADR-0005."""

    def __init__(self, model_name: str = DEFAULT_MODEL, batch_size: int = 32) -> None:
        from fastembed import TextEmbedding  # imported lazily: heavy

        self._model: Any = TextEmbedding(model_name=model_name)
        self._batch_size = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.embed(texts, batch_size=self._batch_size)
        return [_normalise([float(x) for x in v]) for v in vectors]


@lru_cache
def get_embedder(backend: str = "fastembed", model_name: str = DEFAULT_MODEL) -> Embedder:
    if backend == "hash":
        return HashEmbedder()
    if backend == "fastembed":
        return FastEmbedder(model_name)
    raise ValueError(f"unknown embedding backend: {backend}")
