from app.retrieval.fusion import rrf_fuse


def test_empty():
    assert rrf_fuse([]) == []
    assert rrf_fuse([[], []]) == []


def test_single_ranking_preserves_order():
    fused = rrf_fuse([[3, 1, 2]])
    assert [doc_id for doc_id, _ in fused] == [3, 1, 2]


def test_doc_in_both_lists_ranks_higher():
    # 7 同时出现在两路且都靠前，应排第一
    fused = rrf_fuse([[7, 1, 2], [7, 3, 4]])
    assert fused[0][0] == 7


def test_scores_descending():
    fused = rrf_fuse([[1, 2, 3], [3, 2, 1]])
    scores = [s for _, s in fused]
    assert scores == sorted(scores, reverse=True)
