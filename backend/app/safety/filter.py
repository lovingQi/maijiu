"""内容安全：敏感词库 + 输入/输出双向审核 [S2 · Checklist #11]

基础版：敏感词匹配 + 掩码。真实环境可叠加云端审核 API（预留 hook）。
敏感词库后续由运营在后台维护，这里提供默认内置集合。
"""
from __future__ import annotations

from dataclasses import dataclass, field

# 默认内置敏感词（占位示例，上线前由运营在后台补充行业/合规词库）
DEFAULT_SENSITIVE_WORDS: set[str] = {
    "暴力",
    "诈骗",
    "赌博",
    "毒品",
}

_MASK = "***"


@dataclass
class ModerationResult:
    allowed: bool
    filtered_text: str
    hits: list[str] = field(default_factory=list)


class ContentSafety:
    def __init__(self, sensitive_words: set[str] | None = None):
        self._words = set(sensitive_words) if sensitive_words is not None else set(DEFAULT_SENSITIVE_WORDS)

    def add_words(self, words: list[str]) -> None:
        self._words.update(w for w in words if w)

    def set_words(self, words: set[str]) -> None:
        """整体替换敏感词集合（供后台维护后刷新）。"""
        self._words = {w for w in words if w}

    def _scan(self, text: str) -> tuple[str, list[str]]:
        hits: list[str] = []
        out = text or ""
        for w in self._words:
            if w and w in out:
                hits.append(w)
                out = out.replace(w, _MASK)
        return out, hits

    def check_input(self, text: str) -> ModerationResult:
        """输入审核：命中敏感词则拒绝。"""
        filtered, hits = self._scan(text)
        return ModerationResult(allowed=not hits, filtered_text=filtered, hits=hits)

    def check_output(self, text: str) -> ModerationResult:
        """输出审核：命中敏感词则掩码后放行（不中断对话）。"""
        filtered, hits = self._scan(text)
        return ModerationResult(allowed=True, filtered_text=filtered, hits=hits)


_safety: ContentSafety | None = None


def get_content_safety() -> ContentSafety:
    global _safety
    if _safety is None:
        _safety = ContentSafety()
    return _safety
