from app.practice.state import (
    HiddenState,
    Outcome,
    SalesMoveAnalysis,
    StateCalibration,
    Strategy,
    apply_move,
    calibration_from_tool_args,
    fuse_calibration,
    maybe_new_objection,
    parse_calibration,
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


def test_parse_calibration_clamps_and_defaults():
    cal = parse_calibration(
        {"trust": {"dir": "up", "str": 1.5}, "emotion": {"dir": "wrong", "str": 0.3}}
    )
    assert cal.trust_dir == "up" and cal.trust_strength == 1.0  # str 越界被钳到 1.0
    assert cal.emotion_dir == "flat"  # 非法方向归 flat
    assert cal.intent_dir == "flat" and cal.intent_strength == 0.0  # 缺失取默认


def test_fuse_none_equals_machine():
    prev = HiddenState(trust=30, emotion=50, purchase_intent=25)
    machine = HiddenState(trust=36, emotion=54, purchase_intent=28)
    out = fuse_calibration(prev, machine, None)
    assert out.trust == 36 and out.emotion == 54 and out.purchase_intent == 28


def test_fuse_follows_llm_up():
    prev = HiddenState(trust=40, emotion=50, purchase_intent=40)
    machine = HiddenState(trust=40, emotion=50, purchase_intent=42)  # 状态机仅小幅 +2
    cal = StateCalibration(intent_dir="up", intent_strength=1.0)
    out = fuse_calibration(prev, machine, cal)
    assert out.purchase_intent > machine.purchase_intent  # LLM 校准让意愿跟随客户表现更快


def test_fuse_turn_cap():
    prev = HiddenState(trust=50, emotion=50, purchase_intent=50)
    machine = HiddenState(trust=70, emotion=50, purchase_intent=50)  # 状态机大幅 +20
    cal = StateCalibration(trust_dir="up", trust_strength=1.0)
    out = fuse_calibration(prev, machine, cal)
    assert out.trust - prev.trust <= 12  # 单轮变化被 TURN_CAP 钳住
    assert 0 <= out.trust <= 100


def test_calibration_from_tool_args():
    cal = calibration_from_tool_args(
        {
            "reply": "我再想想",
            "trust_dir": "up", "trust_str": 1.5,  # 强度越界
            "emotion_dir": "wrong", "emotion_str": 0.3,  # 非法方向
            "intent_dir": "down", "intent_str": 0.6,
        }
    )
    assert cal.trust_dir == "up" and cal.trust_strength == 1.0  # 钳到 1.0
    assert cal.emotion_dir == "flat"  # 非法方向归 flat
    assert cal.intent_dir == "down" and cal.intent_strength == 0.6

    # 缺失字段取默认（flat / 0.0）
    cal2 = calibration_from_tool_args({"reply": "嗯"})
    assert cal2.trust_dir == "flat" and cal2.trust_strength == 0.0
    assert cal2.intent_dir == "flat" and cal2.intent_strength == 0.0
