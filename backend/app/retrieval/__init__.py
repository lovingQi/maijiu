"""检索模块 [S1 · Checklist #9 / R3 · D1]

职责：向量召回 + 关键词召回（pg_trgm）-> RRF 融合 -> 重排（reranker），
调优至约定 Top-5 命中率（合同 §3.1：50 条测试集，≥80%）。
主链路基于 LlamaIndex（QueryFusionRetriever RRF + 节点后处理重排）；
LlamaIndex 异常时降级到内置 RRF（fusion.rrf_fuse）。
"""
