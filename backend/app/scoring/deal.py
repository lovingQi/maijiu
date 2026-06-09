"""成交判定 + 场景/性格加权（后台可配）[S3 · Checklist #19]

成交意愿 = 归一化加权(信任,情绪,购买意愿) × 场景系数 × 性格系数。
"""
from __future__ import annotations

from app.guardrails.guards import stabilize_score
from app.scoring.dimensions import DEFAULT_DEAL_CONFIG


def judge_deal(
    final_state: dict,
    scene_key: str,
    personality_key: str,
    config: dict | None = None,
) -> float:
    cfg = config or DEFAULT_DEAL_CONFIG
    weights = cfg.get("weights", DEFAULT_DEAL_CONFIG["weights"])
    w_t = float(weights.get("trust", 0.3))
    w_e = float(weights.get("emotion", 0.2))
    w_i = float(weights.get("purchase_intent", 0.5))
    denom = (w_t + w_e + w_i) or 1.0

    base = (
        w_t * float(final_state.get("trust", 0))
        + w_e * float(final_state.get("emotion", 0))
        + w_i * float(final_state.get("purchase_intent", 0))
    ) / denom

    scene_mult = float(cfg.get("scene_weight", {}).get(scene_key, 1.0))
    pers_mult = float(cfg.get("personality_weight", {}).get(personality_key, 1.0))
    return stabilize_score(base * scene_mult * pers_mult)
