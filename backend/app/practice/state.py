"""隐藏决策状态机（纯逻辑，可单测）[S2 · Checklist #15]

逐轮推演客户隐藏状态：信任 / 情绪 / 购买意愿 / 异议栈。
状态机本身不调用 LLM：销售动作分析（SalesMoveAnalysis）由 analyzer 产出后输入此处，
保证核心可确定性测试。
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field

# 成交判定阈值默认值（deal_intent/deal_trust 可由 DealConfig.thresholds 覆盖）
DEFAULT_DEAL_INTENT = 80
DEFAULT_DEAL_TRUST = 60
MANUAL_INTENT_RELAX = 10  # 手动结束放宽量：手动成交意愿线 = deal_intent - 该值
MANUAL_TRUST_FLOOR = 40  # 手动结束的信任护栏

# LLM 校准融合参数（Z2：方向 + 有界强度）
CAL_DIR_SIGN = {"up": 1, "flat": 0, "down": -1}
CAL_MAX_STEP = 8  # 强度=1 时 LLM 单维度想推动的分值上限
W_MACHINE = 0.5  # 状态机增量权重
W_LLM = 0.5  # LLM 校准增量权重
TURN_CAP = 12  # 融合后单维度单轮变化的硬上限


class Strategy(str, enum.Enum):
    cooperate = "cooperate"  # 配合
    hard_bargain = "hard_bargain"  # 刁难
    object = "object"  # 异议
    yield_ = "yield"  # 松口


class Outcome(str, enum.Enum):
    deal = "deal"  # 成交
    no_deal = "no_deal"  # 未成交/谈崩
    undecided = "undecided"  # 未决


@dataclass
class HiddenState:
    trust: int = 30
    emotion: int = 50
    purchase_intent: int = 25
    objection_stack: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "trust": self.trust,
            "emotion": self.emotion,
            "purchase_intent": self.purchase_intent,
            "objection_stack": list(self.objection_stack),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HiddenState":
        return cls(
            trust=int(data.get("trust", 30)),
            emotion=int(data.get("emotion", 50)),
            purchase_intent=int(data.get("purchase_intent", 25)),
            objection_stack=list(data.get("objection_stack", [])),
        )


@dataclass
class SalesMoveAnalysis:
    """对销售本轮发言的结构化分析（0~1 强度）。"""

    value_provided: float = 0.0  # 提供了产品价值/卖点
    addressed_objection: bool = False  # 化解了当前异议
    pushy: float = 0.0  # 施压/逼单程度
    rapport: float = 0.0  # 建立亲和/共情
    asked_question: bool = False  # 挖掘需求


@dataclass
class StateCalibration:
    """LLM 对客户本轮表现的状态校准（方向 up/flat/down + 强度 0~1）。"""

    trust_dir: str = "flat"
    trust_strength: float = 0.0
    emotion_dir: str = "flat"
    emotion_strength: float = 0.0
    intent_dir: str = "flat"
    intent_strength: float = 0.0


def _clamp(v: float, lo: int = 0, hi: int = 100) -> int:
    return int(max(lo, min(hi, round(v))))


def apply_move(state: HiddenState, analysis: SalesMoveAnalysis, dynamics: dict) -> HiddenState:
    """根据销售动作与性格调参，推演出新的隐藏状态。"""
    d = dynamics
    trust = state.trust
    emotion = state.emotion
    intent = state.purchase_intent
    stack = list(state.objection_stack)

    trust += analysis.value_provided * 10 * d.get("value_to_trust", 0.6)
    trust -= analysis.pushy * 8 * d.get("pushy_trust_penalty", 1.0)
    emotion += analysis.rapport * 10 * d.get("rapport_to_emotion", 0.6)
    emotion -= analysis.pushy * 10 * d.get("pushy_emotion_penalty", 1.0)
    intent += analysis.value_provided * 10 * d.get("value_to_intent", 0.6)
    intent -= d.get("intent_decay", 0.8) * 2  # 自然衰减
    intent -= analysis.pushy * 4

    if analysis.addressed_objection and stack:
        stack.pop()  # 化解栈顶异议
        trust += 8 * d.get("objection_to_trust", 0.8)
        intent += 5
    if analysis.asked_question:
        trust += 2
        emotion += 2

    return HiddenState(
        trust=_clamp(trust),
        emotion=_clamp(emotion),
        purchase_intent=_clamp(intent),
        objection_stack=stack,
    )


def parse_calibration(data: dict) -> StateCalibration:
    """将 LLM 输出的校准 JSON 解析为 StateCalibration（容错：非法值取默认/钳制）。

    约定结构：{"trust":{"dir","str"},"emotion":{...},"intent":{...}}。
    """

    def _one(key: str) -> tuple[str, float]:
        d = data.get(key) or {}
        direction = d.get("dir", "flat")
        if direction not in CAL_DIR_SIGN:
            direction = "flat"
        try:
            strength = float(d.get("str", 0.0))
        except (TypeError, ValueError):
            strength = 0.0
        strength = max(0.0, min(1.0, strength))
        return direction, strength

    t_dir, t_str = _one("trust")
    e_dir, e_str = _one("emotion")
    i_dir, i_str = _one("intent")
    return StateCalibration(
        trust_dir=t_dir,
        trust_strength=t_str,
        emotion_dir=e_dir,
        emotion_strength=e_str,
        intent_dir=i_dir,
        intent_strength=i_str,
    )


def calibration_from_tool_args(args: dict) -> StateCalibration:
    """将 function calling 返回的扁平 args 适配为校准对象（复用 parse_calibration 容错）。

    扁平字段：trust_dir/trust_str、emotion_dir/emotion_str、intent_dir/intent_str。
    """
    nested = {
        "trust": {"dir": args.get("trust_dir"), "str": args.get("trust_str")},
        "emotion": {"dir": args.get("emotion_dir"), "str": args.get("emotion_str")},
        "intent": {"dir": args.get("intent_dir"), "str": args.get("intent_str")},
    }
    return parse_calibration(nested)


def fuse_calibration(
    prev: HiddenState,
    machine_state: HiddenState,
    calibration: StateCalibration | None,
    *,
    w_machine: float = W_MACHINE,
    w_llm: float = W_LLM,
    max_step: float = CAL_MAX_STEP,
    turn_cap: float = TURN_CAP,
) -> HiddenState:
    """状态机增量为底盘，叠加 LLM 校准（有上限）融合出最终状态。

    calibration 为 None 时退化为纯状态机结果（占位/解析失败回退）。
    异议栈沿用状态机结果，不参与数值融合。
    """
    dims = (
        ("trust", calibration.trust_dir if calibration else "flat",
         calibration.trust_strength if calibration else 0.0),
        ("emotion", calibration.emotion_dir if calibration else "flat",
         calibration.emotion_strength if calibration else 0.0),
        ("purchase_intent", calibration.intent_dir if calibration else "flat",
         calibration.intent_strength if calibration else 0.0),
    )
    fused: dict[str, int] = {}
    for attr, direction, strength in dims:
        prev_v = getattr(prev, attr)
        machine_delta = getattr(machine_state, attr) - prev_v
        if calibration is None:
            final_delta = machine_delta
        else:
            llm_delta = CAL_DIR_SIGN[direction] * strength * max_step
            fused_delta = w_machine * machine_delta + w_llm * llm_delta
            final_delta = max(-turn_cap, min(turn_cap, fused_delta))
        fused[attr] = _clamp(prev_v + final_delta)
    return HiddenState(
        trust=fused["trust"],
        emotion=fused["emotion"],
        purchase_intent=fused["purchase_intent"],
        objection_stack=list(machine_state.objection_stack),
    )


def select_strategy(state: HiddenState, personality_key: str) -> Strategy:
    """依据隐藏状态与性格选择当轮策略。"""
    # 高意愿 + 足够信任 -> 松口推进成交
    close_trust = 60 if personality_key == "aggressive_bargainer" else 52
    if state.purchase_intent >= 68 and state.trust >= close_trust:
        return Strategy.yield_
    # 有未化解异议或信任过低 -> 提异议
    if state.objection_stack or state.trust < 35:
        return Strategy.object
    # 情绪低或强势型 -> 刁难
    hard_emotion = 45 if personality_key == "aggressive_bargainer" else 35
    if state.emotion < hard_emotion:
        return Strategy.hard_bargain
    return Strategy.cooperate


# 各场景的异议候选（栈空且策略为 object 时按序触发）
_OBJECTIONS = {
    "store_reception": ["价格太贵了", "不确定是不是正品", "送礼担心档次不够"],
    "dealer_negotiation": ["利润空间太薄", "动销没有保障", "市场支持力度不够"],
    "business_banquet": ["这酒撑得起商务场合吗", "能开发票走公账吗", "档次会不会不够看"],
    "wedding_banquet": ["量大能不能再便宜点", "喝不完能不能退", "喜宴这寓意够不够好"],
    "festival_group": ["礼盒包装够不够体面", "能按时批量配送吗", "开票报销方不方便"],
    "online_live": ["网上的能保证是正品吗", "比别家直播间还贵", "口感到底怎么样"],
    "repeat_customer": ["老顾客没有更优惠吗", "和上次买的有啥不一样", "这次值得囤货吗"],
    "collection_invest": ["这个年份有升值空间吗", "怎么保证不是假酒", "存量会不会太多不稀缺"],
    "restaurant_channel": ["利润空间太薄", "卖不动怎么办", "铺货和退换政策是什么"],
    "complaint_dispute": ["这酒我怀疑是假的", "喝着不对你们怎么处理", "之前的承诺没兑现"],
}


def maybe_new_objection(state: HiddenState, scene_key: str) -> str | None:
    """在需要时返回一个尚未提过的新异议（不修改入参）。"""
    candidates = _OBJECTIONS.get(scene_key, _OBJECTIONS["store_reception"])
    for obj in candidates:
        if obj not in state.objection_stack:
            return obj
    return None


def should_end(
    state: HiddenState,
    turn_no: int,
    max_turns: int = 30,
    deal_intent: int = DEFAULT_DEAL_INTENT,
    deal_trust: int = DEFAULT_DEAL_TRUST,
) -> tuple[bool, Outcome]:
    """判断是否收尾及结果。"""
    if state.purchase_intent >= deal_intent and state.trust >= deal_trust:
        return True, Outcome.deal
    if state.trust <= 10 and state.emotion <= 15:
        return True, Outcome.no_deal
    if turn_no >= max_turns:
        return True, (
            Outcome.deal
            if state.purchase_intent >= deal_intent - MANUAL_INTENT_RELAX
            else Outcome.no_deal
        )
    return False, Outcome.undecided


def judge_manual_end(state: HiddenState, deal_intent: int = DEFAULT_DEAL_INTENT) -> Outcome:
    """手动结束三态：略宽成交档(+信任护栏) / 谈崩 / 未决。"""
    if (
        state.purchase_intent >= deal_intent - MANUAL_INTENT_RELAX
        and state.trust >= MANUAL_TRUST_FLOOR
    ):
        return Outcome.deal
    if state.trust <= 10 and state.emotion <= 15:
        return Outcome.no_deal
    return Outcome.undecided
