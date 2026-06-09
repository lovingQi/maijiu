from app.retrieval.chunking import chunk_text


def test_empty_returns_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_short_text_single_chunk():
    assert chunk_text("短文本", max_chars=100, overlap=10) == ["短文本"]


def test_long_text_multiple_chunks_within_limit():
    text = "句子。" * 500  # 1500 字符
    chunks = chunk_text(text, max_chars=200, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)


def test_overlap_capped_when_too_large():
    text = "a" * 300
    chunks = chunk_text(text, max_chars=100, overlap=100)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)


def test_covers_full_text():
    text = "测试覆盖完整内容" * 50
    chunks = chunk_text(text, max_chars=120, overlap=20)
    joined = "".join(chunks)
    # 去重叠后应覆盖原文所有字符
    assert set(text) <= set(joined)
