"""文本切片（纯逻辑，可单测）[S1 · Checklist #8]

按字符长度滑窗切片，带重叠；优先在段落/句子边界附近切分以减少语义割裂。
"""
from app.core.config import get_settings

settings = get_settings()

# 句子/段落边界优先切分点
_BREAK_CHARS = "\n。！？!?；;"


def chunk_text(
    text: str,
    max_chars: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """将文本切成带重叠的片段。

    Args:
        text: 原始文本。
        max_chars: 每片最大字符数（默认取配置）。
        overlap: 相邻片重叠字符数（默认取配置）。
    """
    max_chars = max_chars or settings.chunk_max_chars
    overlap = overlap if overlap is not None else settings.chunk_overlap_chars

    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    if overlap >= max_chars:
        overlap = max_chars // 4

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        # 在窗口尾部附近寻找自然边界（最后 1/4 区间内）
        if end < n:
            window_start = max(start + max_chars * 3 // 4, start + 1)
            cut = -1
            for i in range(end - 1, window_start - 1, -1):
                if text[i] in _BREAK_CHARS:
                    cut = i + 1
                    break
            if cut != -1:
                end = cut
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks
