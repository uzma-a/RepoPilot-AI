import hashlib
import pytest
from qdrant_client import QdrantClient
from app.indexing import embedder, vectors
from app.retrieval import bm25


@pytest.fixture(autouse=True)
def local_vectors(monkeypatch):
    """Real in-memory Qdrant. The stand-in vectors only test plumbing, not retrieval quality."""
    bm25.build.cache_clear()  # tests reuse snapshot IDs
    client = QdrantClient(":memory:")
    monkeypatch.setattr(vectors, "get_client", lambda: client)
    monkeypatch.setattr(embedder, "embed",
                        lambda texts: [[b / 255 for b in hashlib.sha256(t.encode()).digest()] for t in texts])
