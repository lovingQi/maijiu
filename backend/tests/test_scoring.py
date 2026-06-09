from app.practice.state import SalesMoveAnalysis
from app.scoring.deal import judge_deal
from app.scoring.report import build_attributions, build_curve, build_summary
from app.scoring.scorer import composite, score_all
from app.scoring.signals import compute_signals

_INIT = {"trust": 30, "emotion": 50, "purchase_intent": 25}
_FINAL = {"trust": 45, "emotion": 55, "purchase_intent": 40, "objection_stack": []}
_ANALYSES = [
    SalesMoveAnalysis(value_provided=0.8, rapport=0.5, asked_question=True),
    SalesMoveAnalysis(pushy=0.5, value_provided=0.0),
]
_TEXTS = ["这款酒采用传统酱香工艺，口感醇厚。", "赶紧买"]


def test_compute_signals_basic():
    s = compute_signals(_INIT, _FINAL, _ANALYSES, _TEXTS, objections_raised=2, objections_resolved=1)
    assert abs(s["avg_value"] - 0.4) < 1e-6
    assert s["question_ratio"] == 0.5
    assert s["objection_resolve"] == 0.5
    assert abs(s["closing"] - 0.4) < 1e-6
    assert s["net_trust"] == 15
    assert 0.0 <= s["adaptability"] <= 1.0


def test_compute_signals_empty():
    s = compute_signals(_INIT, _FINAL, [], [], 0, 0)
    assert s["avg_value"] == 0.0


def test_score_all_and_composite():
    dims = [
        {"group": "process", "key": "product_presentation", "name": "产品介绍",
         "rule": {"signal": "avg_value", "evidence_field": "value_provided"}, "weight": 1.0},
        {"group": "process", "key": "needs_discovery", "name": "需求挖掘",
         "rule": {"signal": "question_ratio", "evidence_field": "asked_question"}, "weight": 1.0},
    ]
    signals = compute_signals(_INIT, _FINAL, _ANALYSES, _TEXTS, 2, 1)
    per_turn = [{"turn_no": i * 2 + 1, "text": _TEXTS[i], "analysis": _ANALYSES[i]} for i in range(2)]
    results = score_all(dims, signals, per_turn)
    assert len(results) == 2
    pres = next(r for r in results if r["dimension_key"] == "product_presentation")
    assert abs(pres["score"] - 40.0) < 1e-6
    assert len(pres["evidence"]) >= 1  # 有取证
    assert pres["explanation"]
    comp = composite(results, "process")
    assert 0 <= comp <= 100


def test_judge_deal_default_weights():
    score = judge_deal({"trust": 60, "emotion": 60, "purchase_intent": 80}, "store_reception", "hesitant")
    assert abs(score - 70.0) < 1e-6


def test_judge_deal_personality_multiplier():
    base = judge_deal({"trust": 60, "emotion": 60, "purchase_intent": 80}, "store_reception", "hesitant")
    aggressive = judge_deal({"trust": 60, "emotion": 60, "purchase_intent": 80}, "store_reception", "aggressive_bargainer")
    assert aggressive < base  # 强势型默认系数 0.95


def test_build_curve():
    snaps = [
        {"turn_no": 2, "state": {"trust": 40, "emotion": 55, "purchase_intent": 30}},
        {"turn_no": 4, "state": {"trust": 48, "emotion": 60, "purchase_intent": 33}},
    ]
    curve = build_curve(snaps)
    assert curve["rounds"] == [1, 2]
    assert curve["trust"] == [40, 48]


def test_build_attributions():
    per_turn = [
        {"turn_no": 1, "text": "价值介绍", "analysis": SalesMoveAnalysis(value_provided=0.8)},
        {"turn_no": 3, "text": "逼单", "analysis": SalesMoveAnalysis(pushy=0.6)},
        {"turn_no": 5, "text": "化解异议", "analysis": SalesMoveAnalysis(addressed_objection=True)},
    ]
    attrs = build_attributions(per_turn)
    types = {a["type"] for a in attrs}
    assert "highlight" in types and "mistake" in types and "objection" in types


def test_build_summary():
    s = build_summary("deal", 80.0, 70.0, 75.0, "客户态度积极")
    assert "成交" in s and "80" in s
