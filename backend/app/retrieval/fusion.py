"""RRF（Reciprocal Rank Fusion）融合（纯逻辑，可单测）[S1 · Checklist #9]

将多路召回的排序列表融合为统一排序。
score(d) = Σ 1 / (k + rank_i(d))

注：主检索链路已切换至 LlamaIndex QueryFusionRetriever（原生 RRF）；
本实现保留为 LlamaIndex 不可用时的降级方案与单测基线。
"""
from collections.abc import Sequence


def rrf_fuse(rankings: Sequence[Sequence[int]], k: int = 60) -> list[tuple[int, float]]:
    """对多路 id 排序列表做 RRF 融合。

    Args:
        rankings: 多路召回，每路是按相关性降序排列的 id 列表。
        k: RRF 平滑常数（经验值 60）。

    Returns:
        融合后 [(id, score), ...]，按 score 降序。
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
