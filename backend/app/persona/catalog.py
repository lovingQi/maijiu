"""人设与性格目录 [S2 · Checklist #14]

一期收敛为：2 个场景 + 3 个性格变体（合同 §3 范围）。
dynamics 为状态机调参，供 practice.state.apply_move 使用。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scene:
    key: str
    name: str
    context: str  # 注入提示词的场景背景


@dataclass(frozen=True)
class PersonalityVariant:
    key: str
    name: str
    sample_weight: float
    description: str  # 注入提示词的性格描述
    style: str  # 说话风格（提示词 + 占位兜底话术）
    init_trust: int
    init_emotion: int
    init_purchase_intent: int
    # 状态机调参（0~1 影响系数）
    dynamics: dict = field(default_factory=dict)


SCENES: dict[str, Scene] = {
    "store_reception": Scene(
        key="store_reception",
        name="门店接待",
        context="你是走进白酒专卖门店的顾客，正在为送礼/自饮挑选白酒，对价格和品质都比较在意。",
    ),
    "dealer_negotiation": Scene(
        key="dealer_negotiation",
        name="经销商谈判",
        context="你是有意向的区域经销商，正在与品牌方洽谈进货合作，关注利润空间、政策支持与动销。",
    ),
}


PERSONALITIES: dict[str, PersonalityVariant] = {
    "aggressive_bargainer": PersonalityVariant(
        key="aggressive_bargainer",
        name="强势压价型",
        sample_weight=1.0,
        description="说话直接强势，对价格极度敏感，习惯不断施压、质疑、要折扣。",
        style="语气强硬、爱压价，常用反问。",
        init_trust=25,
        init_emotion=45,
        init_purchase_intent=20,
        dynamics={
            "value_to_intent": 0.6,
            "value_to_trust": 0.5,
            "objection_to_trust": 0.8,
            "pushy_emotion_penalty": 1.2,
            "pushy_trust_penalty": 1.0,
            "rapport_to_emotion": 0.6,
            "intent_decay": 1.0,
        },
    ),
    "hesitant": PersonalityVariant(
        key="hesitant",
        name="犹豫纠结型",
        sample_weight=1.0,
        description="性格犹豫，反复比较、难下决心，需要被引导和给予安全感。",
        style="语气迟疑、常说‘再看看/我考虑下’。",
        init_trust=40,
        init_emotion=55,
        init_purchase_intent=30,
        dynamics={
            "value_to_intent": 0.5,
            "value_to_trust": 0.6,
            "objection_to_trust": 0.7,
            "pushy_emotion_penalty": 1.4,
            "pushy_trust_penalty": 1.1,
            "rapport_to_emotion": 0.9,
            "intent_decay": 0.6,
        },
    ),
    "expert": PersonalityVariant(
        key="expert",
        name="专业懂行型",
        sample_weight=1.0,
        description="对白酒工艺/品牌很懂，看重专业度，外行话术会降低其信任。",
        style="语气专业、爱追问细节与数据。",
        init_trust=35,
        init_emotion=60,
        init_purchase_intent=35,
        dynamics={
            "value_to_intent": 0.8,
            "value_to_trust": 0.9,
            "objection_to_trust": 0.9,
            "pushy_emotion_penalty": 0.8,
            "pushy_trust_penalty": 0.9,
            "rapport_to_emotion": 0.5,
            "intent_decay": 0.8,
        },
    ),
}
