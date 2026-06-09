"""LlamaIndex 检索链路单测（脱离 DB，monkeypatch 两路召回）[R3 · D1]"""
from __future__ import annotations

from llama_index.core.schema import NodeWithScore, TextNode

from app.retrieval import li_engine, li_retrievers, service


def _fake_nodes(ids):
    out = []
    for rank, cid in enumerate(ids):
        node = TextNode(
            text=f"切片内容-{cid}",
            id_=str(cid),
            metadata={
                "chunk_id": cid,
                "item_id": 100 + cid,
                "title": f"标题{cid}",
                "category": "product",
                "chunk_meta": {},
            },
        )
        out.append(NodeWithScore(node=node, score=1.0 / (rank + 1)))
    return out


def test_li_retrieve_fusion_and_shape(monkeypatch):
    # 向量召回 [3,1,2]，关键词召回 [3,4,1]：3 在两路都排第一 -> RRF 明确赢家
    monkeypatch.setattr(service, "_vector_search", lambda db, vec, limit: [3, 1, 2])
    monkeypatch.setattr(service, "_keyword_search", lambda db, q, limit: [3, 4, 1])
    monkeypatch.setattr(li_retrievers, "_ids_to_nodes", lambda db, ids: _fake_nodes(ids))

    results = li_engine.retrieve(db=None, query="酱香 53度", top_k=3)
    assert 1 <= len(results) <= 3
    first = results[0]
    assert set(first.keys()) >= {"chunk_id", "item_id", "title", "category", "content", "score", "meta"}
    assert results[0]["chunk_id"] == 3
    assert results[0]["content"] == "切片内容-3"


def test_li_retrieve_empty(monkeypatch):
    monkeypatch.setattr(service, "_vector_search", lambda db, vec, limit: [])
    monkeypatch.setattr(service, "_keyword_search", lambda db, q, limit: [])
    monkeypatch.setattr(li_retrievers, "_ids_to_nodes", lambda db, ids: [])
    assert li_engine.retrieve(db=None, query="x", top_k=3) == []
