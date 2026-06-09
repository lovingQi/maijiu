"""评分信号提取（纯逻辑，可单测）[S3 · Checklist #18]

以隐藏状态机净变化为客观锚，叠加逐轮销售动作聚合，产出 0~1 信号供评分映射。
"""
from __future__ import annotations

from app.practice.state import SalesMoveAnalysis


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def clarity_score(text: str) -> float:
    """表达逻辑启发式：长度适中且有标点结构得分高。"""
    t = (text or "").strip()
    n = len(t)
    if n == 0:
        return 0.0
    if n < 8:
        base = 0.4
    elif n <= 120:
        base = 0.85
    else:
        base = 0.65
    if any(p in t for p in "，。；,.;"):
        base = min(1.0, base + 0.1)
    return base


def compute_signals(
    initial_state: dict,
    final_state: dict,
    analyses: list[SalesMoveAnalysis],
    sales_texts: list[str],
    objections_raised: int,
    objections_resolved: int,
) -> dict:
    n = len(analyses)
    if n == 0:
        return {k: 0.0 for k in (
            "avg_value", "avg_rapport", "low_pushy", "question_ratio", "objection_resolve",
            "closing", "price_handling", "professionalism", "empathy", "clarity", "adaptability",
            "net_trust", "net_emotion", "net_intent",
        )}

    avg_value = sum(a.value_provided for a in analyses) / n
    avg_rapport = sum(a.rapport for a in analyses) / n
    avg_pushy = sum(a.pushy for a in analyses) / n
    low_pushy = 1.0 - avg_pushy
    question_ratio = sum(1 for a in analyses if a.asked_question) / n
    objection_resolve = (objections_resolved / objections_raised) if objections_raised > 0 else 0.7

    final_intent = float(final_state.get("purchase_intent", 0))
    closing = final_intent / 100.0
    price_handling = 0.5 * low_pushy + 0.5 * avg_value
    professionalism = 0.6 * avg_value + 0.4 * low_pushy
    empathy = 0.5 * avg_rapport + 0.5 * question_ratio
    clarity = sum(clarity_score(t) for t in sales_texts) / max(len(sales_texts), 1)

    net_trust = float(final_state.get("trust", 0)) - float(initial_state.get("trust", 0))
    net_emotion = float(final_state.get("emotion", 0)) - float(initial_state.get("emotion", 0))
    net_intent = final_intent - float(initial_state.get("purchase_intent", 0))
    adaptability = _clamp01(0.5 + (net_trust + net_emotion) / 200.0)

    return {
        "avg_value": _clamp01(avg_value),
        "avg_rapport": _clamp01(avg_rapport),
        "low_pushy": _clamp01(low_pushy),
        "question_ratio": _clamp01(question_ratio),
        "objection_resolve": _clamp01(objection_resolve),
        "closing": _clamp01(closing),
        "price_handling": _clamp01(price_handling),
        "professionalism": _clamp01(professionalism),
        "empathy": _clamp01(empathy),
        "clarity": _clamp01(clarity),
        "adaptability": _clamp01(adaptability),
        "net_trust": net_trust,
        "net_emotion": net_emotion,
        "net_intent": net_intent,
    }
