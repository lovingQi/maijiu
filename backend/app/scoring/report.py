"""战报生成：归因 + 曲线 + 总结 [S3 · Checklist #20]"""
from __future__ import annotations


def build_curve(ai_snapshots: list[dict]) -> dict:
    """从客户回合的状态快照构造能力/状态曲线。

    ai_snapshots: [{turn_no, state}], state 含 trust/emotion/purchase_intent。
    """
    rounds, trust, emotion, intent = [], [], [], []
    for i, snap in enumerate(ai_snapshots, 1):
        st = snap.get("state", {})
        rounds.append(i)
        trust.append(st.get("trust", 0))
        emotion.append(st.get("emotion", 0))
        intent.append(st.get("purchase_intent", 0))
    return {"rounds": rounds, "trust": trust, "emotion": emotion, "purchase_intent": intent}


def _quote(t: dict) -> str:
    """取该轮销售原话的截断片段，供归因引用；空文本返回空串。"""
    text = (t.get("text") or "").strip().replace("\n", " ")
    if not text:
        return ""
    snippet = text[:25] + ("…" if len(text) > 25 else "")
    return f'（原话："{snippet}"）'


def build_attributions(per_turn: list[dict]) -> list[dict]:
    """从逐轮销售动作归因关键回合（亮点/失误/异议化解/共情/提问）。"""
    attributions: list[dict] = []
    if not per_turn:
        return attributions

    best = max(per_turn, key=lambda t: t["analysis"].value_provided)
    if best["analysis"].value_provided >= 0.3:
        attributions.append(
            {"turn_no": best["turn_no"], "round_no": (best["turn_no"] + 1) // 2,
             "type": "highlight",
             "desc": "有效传递了产品价值/卖点" + _quote(best)}
        )

    best_rapport = max(per_turn, key=lambda t: t["analysis"].rapport)
    if best_rapport["analysis"].rapport >= 0.3:
        attributions.append(
            {"turn_no": best_rapport["turn_no"], "round_no": (best_rapport["turn_no"] + 1) // 2,
             "type": "highlight",
             "desc": "共情到位，拉近与客户距离" + _quote(best_rapport)}
        )

    asked = next((t for t in per_turn if t["analysis"].asked_question), None)
    if asked is not None:
        attributions.append(
            {"turn_no": asked["turn_no"], "round_no": (asked["turn_no"] + 1) // 2,
             "type": "highlight",
             "desc": "主动提问挖掘客户需求" + _quote(asked)}
        )

    worst = max(per_turn, key=lambda t: t["analysis"].pushy)
    if worst["analysis"].pushy >= 0.3:
        attributions.append(
            {"turn_no": worst["turn_no"], "round_no": (worst["turn_no"] + 1) // 2,
             "type": "mistake",
             "desc": "施压/逼单过急，易引起客户反感" + _quote(worst)}
        )

    for t in per_turn:
        if t["analysis"].addressed_objection:
            attributions.append(
                {"turn_no": t["turn_no"], "round_no": (t["turn_no"] + 1) // 2,
                 "type": "objection",
                 "desc": "化解了客户异议" + _quote(t)}
            )
    return attributions


def build_summary(
    outcome: str | None, process: float, soft: float, deal: float, session_summary: str
) -> str:
    outcome_cn = {"deal": "成交", "no_deal": "未成交", "undecided": "未决"}.get(outcome or "", "未决")
    head = f"本局结果：{outcome_cn}。过程力 {process} 分、软实力 {soft} 分、成交意愿 {deal} 分。"
    tail = f" 关键过程：{session_summary}" if session_summary else ""
    return head + tail
