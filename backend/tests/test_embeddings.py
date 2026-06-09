from app.core.config import get_settings
from app.retrieval.embeddings import LocalHashEmbeddingProvider


def test_local_embedding_dim_and_determinism():
    dim = get_settings().embedding_dim
    p = LocalHashEmbeddingProvider(dim=dim)
    v1 = p.embed_one("白酒推荐")
    v2 = p.embed_one("白酒推荐")
    assert len(v1) == dim
    assert v1 == v2  # 确定性
    assert p.is_placeholder is True


def test_local_embedding_batch():
    p = LocalHashEmbeddingProvider(dim=8)
    vecs = p.embed(["a", "b", "c"])
    assert len(vecs) == 3
    assert all(len(v) == 8 for v in vecs)
