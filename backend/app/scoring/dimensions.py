"""默认评分维度与成交权重（种子配置）[S3 · Checklist #18,19]

过程力：需求挖掘/产品介绍/异议处理/价格谈判/促成成交
软实力：亲和力/表达逻辑/应变/专业自信/倾听共情
均可由培训部在后台调整（维度开关、权重、信号映射）。
"""

# group, key, name, signal, evidence_field, weight
DEFAULT_DIMENSIONS = [
    # 过程力
    {"group": "process", "key": "needs_discovery", "name": "需求挖掘", "signal": "question_ratio", "evidence_field": "asked_question", "weight": 1.0},
    {"group": "process", "key": "product_presentation", "name": "产品介绍", "signal": "avg_value", "evidence_field": "value_provided", "weight": 1.0},
    {"group": "process", "key": "objection_handling", "name": "异议处理", "signal": "objection_resolve", "evidence_field": "addressed_objection", "weight": 1.2},
    {"group": "process", "key": "price_negotiation", "name": "价格谈判", "signal": "price_handling", "evidence_field": "value_provided", "weight": 1.0},
    {"group": "process", "key": "closing", "name": "促成成交", "signal": "closing", "evidence_field": "value_provided", "weight": 1.2},
    # 软实力
    {"group": "soft", "key": "rapport", "name": "亲和力", "signal": "avg_rapport", "evidence_field": "rapport", "weight": 1.0},
    {"group": "soft", "key": "clarity", "name": "表达逻辑", "signal": "clarity", "evidence_field": "value_provided", "weight": 1.0},
    {"group": "soft", "key": "adaptability", "name": "应变", "signal": "adaptability", "evidence_field": "value_provided", "weight": 1.0},
    {"group": "soft", "key": "professionalism", "name": "专业自信", "signal": "professionalism", "evidence_field": "value_provided", "weight": 1.0},
    {"group": "soft", "key": "empathy", "name": "倾听共情", "signal": "empathy", "evidence_field": "rapport", "weight": 1.0},
]

DEFAULT_DEAL_CONFIG = {
    "name": "default",
    "weights": {"trust": 0.3, "emotion": 0.2, "purchase_intent": 0.5},
    "thresholds": {"deal_intent": 80, "deal_trust": 60, "excellent_overall": 80},
    "scene_weight": {"store_reception": 1.0, "dealer_negotiation": 1.0},
    "personality_weight": {
        "aggressive_bargainer": 0.95,
        "hesitant": 1.0,
        "expert": 1.0,
    },
}
