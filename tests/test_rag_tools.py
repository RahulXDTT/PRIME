# tests/test_rag_tools.py
"""Unit tests for rag_tools.py."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from prime.tools.rag_tools import (
    RagChunk,
    RagIndex,
    _cosine_similarity,
    _split_into_chunks,
    retrieve,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def extract_dir(tmp_path):
    """Minimal extract dir with text.md and one table."""
    text = (
        "---\n## Page 1\n"
        "The company reported revenue of ₹1000 crore in FY2023. "
        "This represents a growth of 15% over FY2022. " * 40
        + "\n---\n## Page 2\n"
        "Total assets stood at ₹5000 crore. " * 40
    )
    (tmp_path / "text.md").write_text(text, encoding="utf-8")

    tables_dir = tmp_path / "tables"
    tables_dir.mkdir()
    (tables_dir / "page_002_table_01.csv").write_text(
        "Metric,FY2023,FY2022\nRevenue,1000,870\nPAT,120,95\n",
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture()
def simple_index():
    """A hand-crafted RagIndex with known embeddings for retrieval tests."""
    dim = 4
    chunks = [
        RagChunk(idx=0, text="revenue grew by 15%", source="text.md:p.1", embedding=[1.0, 0.0, 0.0, 0.0]),
        RagChunk(idx=1, text="total assets are large", source="text.md:p.2", embedding=[0.0, 1.0, 0.0, 0.0]),
        RagChunk(idx=2, text="cash flow improved", source="text.md:p.3", embedding=[0.0, 0.0, 1.0, 0.0]),
        RagChunk(idx=3, text="profit after tax increased", source="tables/page_002.csv", embedding=[0.0, 0.0, 0.0, 1.0]),
    ]
    return RagIndex(chunks=chunks, embed_model="test-model", extract_dir=Path("/tmp"))


# ---------------------------------------------------------------------------
# _split_into_chunks
# ---------------------------------------------------------------------------

class TestSplitIntoChunks:
    def test_returns_non_empty_list(self, extract_dir):
        text = (extract_dir / "text.md").read_text()
        chunks = _split_into_chunks(text)
        assert len(chunks) > 0

    def test_each_chunk_has_text_and_source(self, extract_dir):
        text = (extract_dir / "text.md").read_text()
        chunks = _split_into_chunks(text)
        for chunk_text, source in chunks:
            assert isinstance(chunk_text, str)
            assert len(chunk_text) > 0
            assert isinstance(source, str)

    def test_chunk_size_respected(self):
        long_text = "word " * 2000
        chunks = _split_into_chunks(long_text, chunk_size=100, overlap=10)
        for chunk_text, _ in chunks:
            word_count = len(chunk_text.split())
            assert word_count <= 100

    def test_short_text_single_chunk(self):
        text = "This is a short document."
        chunks = _split_into_chunks(text, chunk_size=400)
        assert len(chunks) == 1
        assert "short document" in chunks[0][0]

    def test_page_source_attribution(self):
        text = "---\n## Page 5\nsome content about revenues\n" + "word " * 50
        chunks = _split_into_chunks(text)
        sources = [src for _, src in chunks]
        assert any("p.5" in s for s in sources)


# ---------------------------------------------------------------------------
# _cosine_similarity
# ---------------------------------------------------------------------------

class TestCosineSimilarity:
    def test_identical_vectors(self):
        a = [1.0, 0.0, 0.0]
        b = np.array([[1.0, 0.0, 0.0]], dtype=np.float32)
        result = _cosine_similarity(a, b)
        assert abs(result[0] - 1.0) < 1e-5

    def test_orthogonal_vectors(self):
        a = [1.0, 0.0, 0.0]
        b = np.array([[0.0, 1.0, 0.0]], dtype=np.float32)
        result = _cosine_similarity(a, b)
        assert abs(result[0]) < 1e-5

    def test_zero_query_vector_returns_zeros(self):
        a = [0.0, 0.0, 0.0]
        b = np.array([[1.0, 0.0, 0.0]], dtype=np.float32)
        result = _cosine_similarity(a, b)
        assert result[0] == 0.0

    def test_returns_correct_shape(self):
        a = [1.0, 0.5, 0.5]
        b = np.random.rand(10, 3).astype(np.float32)
        result = _cosine_similarity(a, b)
        assert result.shape == (10,)

    def test_scores_in_neg1_to_1(self):
        a = [1.0, 0.5, -0.5]
        b = np.random.rand(20, 3).astype(np.float32)
        result = _cosine_similarity(a, b)
        assert np.all(result >= -1.0 - 1e-5)
        assert np.all(result <= 1.0 + 1e-5)


# ---------------------------------------------------------------------------
# retrieve
# ---------------------------------------------------------------------------

class TestRetrieve:
    def _mock_embed(self, vec):
        """Patch _try_sentence_transformers and _embed_texts to return a known query vector."""
        return patch("prime.tools.rag_tools._try_sentence_transformers", return_value=[vec])

    def test_returns_top_k(self, simple_index):
        query_emb = [1.0, 0.0, 0.0, 0.0]  # most similar to chunk 0
        with self._mock_embed(query_emb):
            results = retrieve(simple_index, "revenue", top_k=2)
        assert len(results) == 2

    def test_correct_ranking(self, simple_index):
        query_emb = [0.0, 1.0, 0.0, 0.0]  # most similar to chunk 1 (total assets)
        with self._mock_embed(query_emb):
            results = retrieve(simple_index, "total assets", top_k=1)
        assert results[0].text == "total assets are large"

    def test_top_k_capped_at_index_size(self, simple_index):
        query_emb = [1.0, 0.0, 0.0, 0.0]
        with self._mock_embed(query_emb):
            results = retrieve(simple_index, "anything", top_k=100)
        assert len(results) == len(simple_index.chunks)

    def test_falls_back_when_embed_fails(self, simple_index):
        with patch("prime.tools.rag_tools._try_sentence_transformers", return_value=None):
            with patch("prime.tools.rag_tools._embed_texts", return_value=[[]]):
                results = retrieve(simple_index, "query", top_k=3)
        # Falls back to first top_k chunks
        assert len(results) <= 3


# ---------------------------------------------------------------------------
# build_rag_index — caching
# ---------------------------------------------------------------------------

class TestBuildRagIndexCaching:
    def test_uses_cache_when_model_matches(self, extract_dir):
        """If rag_index.json exists with matching embed_model, skip embedding."""
        cached = {
            "embed_model": "my-model",
            "chunks": [
                {"idx": 0, "text": "hello world", "source": "text.md:p.1", "embedding": [0.1, 0.2]},
            ],
        }
        (extract_dir / "rag_index.json").write_text(json.dumps(cached), encoding="utf-8")

        from prime.tools.rag_tools import build_rag_index
        idx = build_rag_index(extract_dir, embed_model="my-model", force_rebuild=False)
        assert len(idx.chunks) == 1
        assert idx.chunks[0].text == "hello world"

    def test_rebuilds_when_model_mismatch(self, extract_dir):
        """Different embed_model should trigger a fresh build."""
        cached = {
            "embed_model": "old-model",
            "chunks": [
                {"idx": 0, "text": "stale", "source": "text.md:p.1", "embedding": [0.1]},
            ],
        }
        (extract_dir / "rag_index.json").write_text(json.dumps(cached), encoding="utf-8")

        fake_emb = [[0.5] * 8]
        with patch("prime.tools.rag_tools._try_sentence_transformers", return_value=None):
            with patch("prime.tools.rag_tools._embed_texts", return_value=fake_emb * 200):
                from prime.tools.rag_tools import build_rag_index
                idx = build_rag_index(extract_dir, embed_model="new-model", force_rebuild=False)
        # Chunks come from actual text, not the stale cache
        assert any(c.text != "stale" for c in idx.chunks)

    def test_missing_text_raises(self, tmp_path):
        from prime.tools.rag_tools import build_rag_index
        with pytest.raises(FileNotFoundError, match="text.md"):
            build_rag_index(tmp_path, embed_model="any")
