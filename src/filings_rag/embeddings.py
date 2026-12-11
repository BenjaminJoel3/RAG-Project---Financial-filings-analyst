"""Text embeddings for retrieval.

The default is a small open-source model (BGE-small) run locally through ONNX Runtime, so
indexing and search cost nothing per call and no PyTorch install is needed. A
deterministic hashing embedder stands in for it in tests and CI, where downloading model
weights would be slow.
"""

from __future__ import annotations

import hashlib
import re
from typing import Protocol

import numpy as np

# BGE models expect this instruction in front of search queries (not documents).
BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    dimension: int

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


class FastEmbedEmbedder:
    """Open-source embedding model run locally through ONNX Runtime (no PyTorch).

    The model (about 70 MB for BGE-small) downloads on first use and is cached.
    """

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", batch_size: int = 64) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name)
        self._batch_size = batch_size
        self._query_prefix = BGE_QUERY_INSTRUCTION if "bge" in model_name.lower() else ""
        self.dimension = int(self._encode(["dimension probe"]).shape[1])

    def _encode(self, texts: list[str]) -> np.ndarray:
        vectors = np.asarray(
            list(self._model.embed(texts, batch_size=self._batch_size)), dtype=np.float32
        )
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return self._encode(texts)

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode([self._query_prefix + text])[0]


class HashingEmbedder:
    """Bag-of-words vectors via feature hashing: no model, deterministic, test-only quality."""

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension

    def _embed(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimension, dtype=np.float32)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            digest = hashlib.md5(token.encode()).digest()
            vector[int.from_bytes(digest[:4], "little") % self.dimension] += 1.0
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._embed(t) for t in texts]) if texts else np.zeros((0, self.dimension))

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed(text)


def make_embedder(name: str) -> Embedder:
    if name == "hashing":
        return HashingEmbedder()
    return FastEmbedEmbedder(name)
