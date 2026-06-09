"""三大守护（基础版）[S2 · Checklist #11]

- 人设守护：防止 AI 客户"出戏"（输出校验 + 清洗）
- 知识守护：强制基于检索证据作答，证据不足则澄清/拒答（防编造）
- 评分守护：分数稳定化（基础接口，S3 评分时使用）
"""
from __future__ import annotations

import re

# ---------- 人设守护 ----------

# 暴露"AI 身份"的破绽短语
_AI_TELLS = [
    "作为一个ai",
    "作为ai",
    "作为人工智能",
    "语言模型",
    "我是一个ai",
    "我是人工智能",
    "as an ai",
    "language model",
]


def validate_in_character(text: str) -> tuple[bool, str]:
    """检查 AI 客户回复是否出戏。返回 (是否合格, 清洗后文本)。"""
    if not text:
        return True, text
    lowered = text.lower()
    in_character = not any(tell in lowered for tell in _AI_TELLS)
    cleaned = text
    if not in_character:
        # 简单清洗：删除出戏句子
        sentences = re.split(r"(?<=[。！？!?\n])", text)
        kept = [s for s in sentences if not any(t in s.lower() for t in _AI_TELLS)]
        cleaned = "".join(kept).strip() or text
    return in_character, cleaned


# ---------- 知识守护 ----------

_INSUFFICIENT_REPLY = "抱歉，我暂时没有查到这方面的准确信息，您能再说得具体一点吗？"


def has_sufficient_context(contexts: list[str], min_count: int = 1) -> bool:
    return len([c for c in contexts if c and c.strip()]) >= min_count


def build_grounded_system_prompt(contexts: list[str]) -> str:
    """构造"强制基于证据作答"的系统提示。"""
    joined = "\n\n".join(f"[资料{i + 1}] {c}" for i, c in enumerate(contexts) if c.strip())
    return (
        "你是酒类销售知识助手。只能依据下列【知识资料】回答用户问题，"
        "不得编造资料之外的信息；若资料不足以回答，请明确说明并请用户补充。\n\n"
        f"【知识资料】\n{joined}"
    )


def insufficient_context_reply() -> str:
    return _INSUFFICIENT_REPLY


# ---------- 评分守护 ----------


def stabilize_score(score: float, lo: float = 0.0, hi: float = 100.0) -> float:
    """将分数夹紧到合法区间并取整到 1 位小数（防越界/抖动）。"""
    return round(max(lo, min(hi, score)), 1)
