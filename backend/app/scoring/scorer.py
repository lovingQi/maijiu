"""过程力 + 软实力评分（规则 + 取证 + 可解释）[S3 · Checklist #18]

每个维度按其 rule.signal 映射到 0~100 分，并附对话取证与解释。
评分守护（stabilize_score）保证分数落在合法区间。
"""
from __future__ import annotations

from app.guardrails.guards import stabilize_score


def _qualitative(score: float) -> str:
    if score >= 75:
        return "表现较好"
    if score >= 50:
        return "表现一般"
    return "有待提升"


def _select_evidence(per_turn: list[dict], field: str, limit: int = 2) -> list[dict]:
    scored: list[tuple[dict, float]] = []
    for t in per_turn:
        val = getattr(t["analysis"], field, None)
        if val is None:
            continue
        if isinstance(val, bool):
            if val:
                scored.append((t, 1.0))
        elif float(val) > 0:
            scored.append((t, float(val)))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [{"turn_no": t["turn_no"], "snippet": (t["text"] or "")[:40]} for t, _ in scored[:limit]]


def score_dimension(dim: dict, signals: dict, per_turn: list[dict]) -> dict:
    rule = dim.get("rule") or {}
    signal_key = rule.get("signal", dim.get("signal"))
    evidence_field = rule.get("evidence_field", dim.get("evidence_field", "value_provided"))
    raw = float(signals.get(signal_key, 0.0))
    score = stabilize_score(raw * 100)
    evidence = _select_evidence(per_turn, evidence_field)
    if evidence:
        explanation = f"{dim['name']}{_qualitative(score)}（{score}分），依据 {len(evidence)} 处对话表现。"
    else:
        explanation = f"{dim['name']}{_qualitative(score)}（{score}分），本局缺少明显相关动作。"
    return {
        "group": dim["group"],
        "dimension_key": dim["key"],
        "dimension_name": dim["name"],
        "score": score,
        "evidence": evidence,
        "explanation": explanation,
        "weight": float(dim.get("weight", 1.0)),
    }


def score_all(dimensions: list[dict], signals: dict, per_turn: list[dict]) -> list[dict]:
    return [score_dimension(d, signals, per_turn) for d in dimensions]


def composite(results: list[dict], group: str) -> float:
    items = [r for r in results if r["group"] == group]
    total_w = sum(r["weight"] for r in items) or 1.0
    return stabilize_score(sum(r["score"] * r["weight"] for r in items) / total_w)
