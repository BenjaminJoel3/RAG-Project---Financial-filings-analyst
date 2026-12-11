import sys
from types import SimpleNamespace

import numpy as np
import pytest

from filings_rag.embeddings import BGE_QUERY_INSTRUCTION, FastEmbedEmbedder, HashingEmbedder


class FakeTextEmbedding:
    """Stands in for fastembed.TextEmbedding: returns unnormalised 3-d vectors."""

    seen: list[str] = []

    def __init__(self, model_name):
        self.model_name = model_name

    def embed(self, texts, batch_size=64):
        for text in texts:
            FakeTextEmbedding.seen.append(text)
            yield np.array([3.0, 4.0, float(len(text) % 2)])


@pytest.fixture()
def fake_fastembed(monkeypatch):
    FakeTextEmbedding.seen = []
    monkeypatch.setitem(sys.modules, "fastembed", SimpleNamespace(TextEmbedding=FakeTextEmbedding))


def test_fastembed_embedder_normalises_and_reports_dimension(fake_fastembed):
    embedder = FastEmbedEmbedder("BAAI/bge-small-en-v1.5")
    assert embedder.dimension == 3
    vectors = embedder.embed_documents(["ab", "abc"])
    assert vectors.shape == (2, 3)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0)
    assert embedder.embed_documents([]).shape == (0, 3)


def test_bge_queries_get_the_search_instruction_but_documents_do_not(fake_fastembed):
    embedder = FastEmbedEmbedder("BAAI/bge-small-en-v1.5")
    embedder.embed_documents(["Net sales increased."])
    embedder.embed_query("What was revenue?")
    assert FakeTextEmbedding.seen[-2] == "Net sales increased."
    assert FakeTextEmbedding.seen[-1] == BGE_QUERY_INSTRUCTION + "What was revenue?"


def test_other_models_get_no_query_prefix(fake_fastembed):
    FastEmbedEmbedder("sentence-transformers/all-MiniLM-L6-v2").embed_query("q")
    assert FakeTextEmbedding.seen[-1] == "q"


def test_hashing_embedder_is_deterministic_and_normalised():
    a = HashingEmbedder().embed_query("Azure cloud revenue")
    b = HashingEmbedder().embed_query("Azure cloud revenue")
    assert np.array_equal(a, b)
    assert np.linalg.norm(a) == pytest.approx(1.0)
