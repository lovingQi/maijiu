"""人设与性格目录 [S2 · Checklist #14 / 增量扩充]

场景 10 个 + 性格 11 个变体（在合同 §3 基础上按甲方要求扩充）。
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
    "business_banquet": Scene(
        key="business_banquet",
        name="商务宴请",
        context="你是为公司重要商务宴请挑选用酒的企业采购负责人，预算充足，最看重品牌档次与场面，对单价不敏感但讨厌被敷衍。",
    ),
    "wedding_banquet": Scene(
        key="wedding_banquet",
        name="婚宴喜宴",
        context="你是为自家婚宴采购喜酒的家属，需求量大、预算敏感，关注喜庆寓意、套餐价格、赠品与配送退换。",
    ),
    "festival_group": Scene(
        key="festival_group",
        name="节庆团购",
        context="你是为单位采购中秋/春节福利的行政负责人，关注礼盒包装是否体面、能否开票报销、批量价格与按时配送。",
    ),
    "online_live": Scene(
        key="online_live",
        name="线上直播",
        context="你是在电商直播间咨询的年轻消费者，追问性价比、真伪保障、口感与活动优惠，决策快但挑剔。",
    ),
    "repeat_customer": Scene(
        key="repeat_customer",
        name="老顾客复购",
        context="你是这家店的老顾客，已有一定信任，回来看看有没有新品或活动，关注熟客优惠与是否值得囤货。",
    ),
    "collection_invest": Scene(
        key="collection_invest",
        name="收藏投资",
        context="你是有收藏与投资意图的买家，关注年份、稀缺性、防伪与升值潜力，专业且谨慎。",
    ),
    "restaurant_channel": Scene(
        key="restaurant_channel",
        name="餐饮铺货",
        context="你是餐饮店/烟酒店老板，正在考虑进货铺货，关注动销、利润、铺货政策、退换与账期。",
    ),
    "complaint_dispute": Scene(
        key="complaint_dispute",
        name="投诉质疑",
        context="你是带着不满前来的客户，怀疑买到的酒是假货或存在质量/售后问题，情绪较激动，需要被安抚并给出合理解决方案。",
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
    "easygoing": PersonalityVariant(
        key="easygoing",
        name="随和好说话型",
        sample_weight=1.0,
        description="性格随和、容易被说服，沟通氛围好，对合理建议大多接受。",
        style="语气轻松友好，常说‘行啊/听你的/那就这个吧’。",
        init_trust=55,
        init_emotion=70,
        init_purchase_intent=45,
        dynamics={
            "value_to_intent": 0.7,
            "value_to_trust": 0.8,
            "objection_to_trust": 0.8,
            "pushy_emotion_penalty": 0.7,
            "pushy_trust_penalty": 0.7,
            "rapport_to_emotion": 0.8,
            "intent_decay": 0.6,
        },
    ),
    "novice": PersonalityVariant(
        key="novice",
        name="外行小白型",
        sample_weight=1.0,
        description="对白酒几乎不懂，容易被专业名词绕晕，需要被通俗讲解和引导。",
        style="语气好奇外行，常问‘这个跟那个有啥区别/我不太懂’。",
        init_trust=40,
        init_emotion=60,
        init_purchase_intent=35,
        dynamics={
            "value_to_intent": 0.7,
            "value_to_trust": 0.9,
            "objection_to_trust": 0.8,
            "pushy_emotion_penalty": 1.0,
            "pushy_trust_penalty": 1.0,
            "rapport_to_emotion": 0.7,
            "intent_decay": 0.7,
        },
    ),
    "enthusiastic_rambler": PersonalityVariant(
        key="enthusiastic_rambler",
        name="热情跑题型",
        sample_weight=1.0,
        description="热情健谈但容易跑题，聊得开心却迟迟不进入成交。",
        style="语气热络爱闲聊，常把话题带偏。",
        init_trust=50,
        init_emotion=70,
        init_purchase_intent=35,
        dynamics={
            "value_to_intent": 0.5,
            "value_to_trust": 0.6,
            "objection_to_trust": 0.7,
            "pushy_emotion_penalty": 1.0,
            "pushy_trust_penalty": 0.9,
            "rapport_to_emotion": 0.9,
            "intent_decay": 0.9,
        },
    ),
    "face_driven": PersonalityVariant(
        key="face_driven",
        name="面子驱动型",
        sample_weight=1.0,
        description="重身份与场合面子，价格不太敏感但要被尊重和凸显档次。",
        style="语气讲究排场，常说‘要拿得出手/不能掉价’。",
        init_trust=40,
        init_emotion=60,
        init_purchase_intent=40,
        dynamics={
            "value_to_intent": 0.8,
            "value_to_trust": 0.7,
            "objection_to_trust": 0.7,
            "pushy_emotion_penalty": 0.8,
            "pushy_trust_penalty": 0.8,
            "rapport_to_emotion": 0.7,
            "intent_decay": 0.8,
        },
    ),
    "penny_pincher": PersonalityVariant(
        key="penny_pincher",
        name="精打细算型",
        sample_weight=1.0,
        description="理性精明，逐项比价、计算单位价格，执着于赠品与折扣。",
        style="语气精打细算，爱算账，问‘有没有赠品/算下来多少钱一瓶’。",
        init_trust=35,
        init_emotion=50,
        init_purchase_intent=30,
        dynamics={
            "value_to_intent": 0.6,
            "value_to_trust": 0.6,
            "objection_to_trust": 0.7,
            "pushy_emotion_penalty": 1.2,
            "pushy_trust_penalty": 1.1,
            "rapport_to_emotion": 0.6,
            "intent_decay": 0.9,
        },
    ),
    "aloof_silent": PersonalityVariant(
        key="aloof_silent",
        name="高冷沉默型",
        sample_weight=1.0,
        description="话少高冷、不轻易表态，需要销售主动挖掘需求与破冰。",
        style="语气冷淡简短，常以‘嗯/再说/随便看看’回应。",
        init_trust=30,
        init_emotion=45,
        init_purchase_intent=25,
        dynamics={
            "value_to_intent": 0.6,
            "value_to_trust": 0.6,
            "objection_to_trust": 0.7,
            "pushy_emotion_penalty": 1.1,
            "pushy_trust_penalty": 1.0,
            "rapport_to_emotion": 0.4,
            "intent_decay": 0.8,
        },
    ),
    "impulsive_regretful": PersonalityVariant(
        key="impulsive_regretful",
        name="冲动易反悔型",
        sample_weight=1.0,
        description="容易被促销和气氛打动而冲动下单，但事后易动摇反悔。",
        style="语气一时上头，常说‘那就要了吧——不过我再想想’。",
        init_trust=45,
        init_emotion=65,
        init_purchase_intent=50,
        dynamics={
            "value_to_intent": 0.9,
            "value_to_trust": 0.7,
            "objection_to_trust": 0.8,
            "pushy_emotion_penalty": 0.9,
            "pushy_trust_penalty": 0.9,
            "rapport_to_emotion": 0.8,
            "intent_decay": 1.2,
        },
    ),
    "suspicious_cautious": PersonalityVariant(
        key="suspicious_cautious",
        name="多疑谨慎型",
        sample_weight=1.0,
        description="戒心重、怕被坑，反复确认真伪、售后与承诺，难取得信任。",
        style="语气警惕多疑，常追问‘是不是真的/出问题怎么办’。",
        init_trust=20,
        init_emotion=45,
        init_purchase_intent=20,
        dynamics={
            "value_to_intent": 0.6,
            "value_to_trust": 0.7,
            "objection_to_trust": 0.6,
            "pushy_emotion_penalty": 1.3,
            "pushy_trust_penalty": 1.2,
            "rapport_to_emotion": 0.6,
            "intent_decay": 0.9,
        },
    ),
}
