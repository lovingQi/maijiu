from app.practice.state import (
    HiddenState,
    Outcome,
    SalesMoveAnalysis,
    Strategy,
    apply_move,
    maybe_new_objection,
    select_strategy,
    should_end,
)

_DYN = {
    "value_to_intent": 0.8,
    "value_to_trust": 0.9,
    "objection_to_trust": 0.9,
    "pushy_emotion_penalty": 0.8,
    "pushy_trust_penalty": 0.9,
    "rapport_to_emotion": 0.5,
    "intent_decay": 0.8,
}


def test_value_raises_trust_and_intent():
    s = HiddenState(trust=30, emotion=50, purchase_intent=25)
    a = SalesMoveAnalysis(value_provided=1.0)
    out = apply_move(s, a, _DYN)
    assert out.trust > 30
    assert out.purchase_intent > 25


def test_pushy_lowers_trust_and_emotion():
    s = HiddenState(trust=40, emotion=50, purchase_intent=40)
    a = SalesMoveAnalysis(pushy=1.0)
    out = apply_move(s, a, _DYN)
    assert out.trust < 40
    assert out.emotion < 50


def test_addressed_objection_pops_stack():
    s = HiddenState(trust=30, emotion=50, purchase_intent=25, objection_stack=["价格太贵了"])
    a = SalesMoveAnalysis(addressed_objection=True, value_provided=0.5)
    out = apply_move(s, a, _DYN)
    assert out.objection_stack == []


def test_clamp_bounds():
    s = HiddenState(trust=2, emotion=2, purchase_intent=2)
    out = apply_move(s, SalesMoveAnalysis(pushy=1.0), _DYN)
    assert 0 <= out.trust <= 100
    assert 0 <= out.emotion <= 100


def test_select_strategy_yield():
    s = HiddenState(trust=60, emotion=60, purchase_intent=70)
    assert select_strategy(s, "hesitant") == Strategy.yield_


def test_select_strategy_object_on_objection():
    s = HiddenState(trust=50, emotion=60, purchase_intent=40, objection_stack=["价格太贵了"])
    assert select_strategy(s, "hesitant") == Strategy.object


def test_select_strategy_hard_bargain_low_emotion():
    s = HiddenState(trust=45, emotion=20, purchase_intent=30)
    assert select_strategy(s, "hesitant") == Strategy.hard_bargain


def test_select_strategy_cooperate_default():
    s = HiddenState(trust=50, emotion=60, purchase_intent=40)
    assert select_strategy(s, "hesitant") == Strategy.cooperate


def test_should_end_deal():
    ended, outcome = should_end(HiddenState(trust=60, emotion=50, purchase_intent=80), turn_no=5)
    assert ended and outcome == Outcome.deal


def test_should_end_no_deal_on_breakdown():
    ended, outcome = should_end(HiddenState(trust=8, emotion=10, purchase_intent=5), turn_no=5)
    assert ended and outcome == Outcome.no_deal


def test_should_end_max_turns():
    ended, outcome = should_end(HiddenState(trust=40, emotion=40, purchase_intent=40), turn_no=30)
    assert ended and outcome in (Outcome.deal, Outcome.no_deal)


def test_maybe_new_objection_unique():
    s = HiddenState(objection_stack=["价格太贵了"])
    obj = maybe_new_objection(s, "store_reception")
    assert obj is not None and obj not in s.objection_stack
