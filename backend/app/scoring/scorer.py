"""过程力 + 软实力评分（规则 + LLM + 取证 + 可解释）[S3 · Checklist #18 / R1 · D3+D8]

每个维度按其 rule.signal 映射到规则分（0~100），再与 LLM 评分按配置权重融合；
维度合成权重叠加场景/性格系数；评分守护（stabilize_score）保证分数落在合法区间。
"""
from __future__ import annotations

from app.core.config import get_settings
from app.guardrails.guards import stabilize_score


def _llm_weight() -> float:
    return get_settings().scoring_llm_weight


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
    return [
        {"turn_no": t["turn_no"], "round_no": (t["turn_no"] + 1) // 2,
         "snippet": (t["text"] or "")[:40]}
        for t, _ in scored[:limit]
    ]


def blend_score(rule_score: float, llm_score: float | None, llm_weight: float) -> float:
    """规则分与 LLM 分按权重融合；LLM 缺失时退回纯规则分。"""
    if llm_score is None:
        return stabilize_score(rule_score)
    w = max(0.0, min(1.0, llm_weight))
    return stabilize_score(rule_score * (1 - w) + llm_score * w)


def score_dimension(
    dim: dict,
    signals: dict,
    per_turn: list[dict],
    *,
    llm_part: dict | None = None,
    scene_key: str = "",
    personality_key: str = "",
) -> dict:
    rule = dim.get("rule") or {}
    signal_key = rule.get("signal", dim.get("signal"))
    evidence_field = rule.get("evidence_field", dim.get("evidence_field", "value_provided"))
    raw = float(signals.get(signal_key, 0.0))
    rule_score = stabilize_score(raw * 100)

    llm_score: float | None = None
    if llm_part and llm_part.get("score") is not None:
        llm_score = float(llm_part["score"])
    score = blend_score(rule_score, llm_score, _llm_weight())

    evidence = _select_evidence(per_turn, evidence_field)
    llm_reason = (llm_part or {}).get("reason", "").strip()
    if llm_reason:
        explanation = f"{dim['name']}：{llm_reason}（{score}分，规则+模型综合）。"
    elif evidence:
        explanation = f"{dim['name']}{_qualitative(score)}（{score}分），依据 {len(evidence)} 处对话表现。"
    else:
        explanation = f"{dim['name']}{_qualitative(score)}（{score}分），本局缺少明显相关动作。"

    weight = float(dim.get("weight", 1.0))
    scene_mult = float((dim.get("scene_weight") or {}).get(scene_key, 1.0))
    personality_mult = float((dim.get("personality_weight") or {}).get(personality_key, 1.0))
    eff_weight = weight * scene_mult * personality_mult

    return {
        "group": dim["group"],
        "dimension_key": dim["key"],
        "dimension_name": dim["name"],
        "score": score,
        "evidence": evidence,
        "explanation": explanation,
        "weight": weight,
        "eff_weight": eff_weight,
        "extra": {"rule_score": rule_score, "llm_score": llm_score, "eff_weight": eff_weight},
    }


def score_all(
    dimensions: list[dict],
    signals: dict,
    per_turn: list[dict],
    *,
    llm_map: dict[str, dict] | None = None,
    scene_key: str = "",
    personality_key: str = "",
) -> list[dict]:
    llm_map = llm_map or {}
    return [
        score_dimension(
            d,
            signals,
            per_turn,
            llm_part=llm_map.get(d["key"]),
            scene_key=scene_key,
            personality_key=personality_key,
        )
        for d in dimensions
    ]


def composite(results: list[dict], group: str) -> float:
    items = [r for r in results if r["group"] == group]
    total_w = sum(r.get("eff_weight", r["weight"]) for r in items) or 1.0
    weighted = sum(r["score"] * r.get("eff_weight", r["weight"]) for r in items)
    return stabilize_score(weighted / total_w)
