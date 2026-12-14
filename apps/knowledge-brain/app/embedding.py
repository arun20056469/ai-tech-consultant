"""Embedding provider.

The default provider is a deterministic hashing bag-of-words embedder. It needs
no network, no model download and no API spend, which keeps the capstone
reproducible offline. The interface is intentionally small so a hosted embedder
can be swapped in without touching ingestion or retrieval.
"""

from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod

from .text import term_counts


class Embedder(ABC):
    dim: int

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class HashingEmbedder(Embedder):
    """Signed hashing trick over unigrams + bigrams, then L2 normalised."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for term, count in term_counts(text).items():
            digest = hashlib.blake2b(term.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign * (1.0 + math.log(count))
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


_embedder: Embedder | None = None


def get_embedder(dim: int = 256) -> Embedder:
    global _embedder
    if _embedder is None or _embedder.dim != dim:
        _embedder = HashingEmbedder(dim)
    return _embedder
