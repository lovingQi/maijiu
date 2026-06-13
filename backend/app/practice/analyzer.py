"""销售动作分析 [S2 · 支撑 #15/#16]

将销售本轮发言解析为 SalesMoveAnalysis。
- 配置真实 LLM 时：用模型抽取结构化分析（失败回退启发式）。
- 占位模式：用关键词启发式（确定性，可测试）。
"""
from __future__ import annotations

import json

from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.practice.state import SalesMoveAnalysis

_VALUE_WORDS = ["工艺", "口感", "年份", "品质", "原料", "获奖", "卖点", "价值", "品牌", "限量", "酱香", "浓香", "窖藏", "精酿", "原浆", "麦芽", "产区", "橡木桶", "单宁", "酒庄", "陈酿", "手工"]
_OBJECTION_RESOLVE_WORDS = ["保证", "正品", "防伪", "划算", "性价比", "值", "优惠", "质量", "品质", "支持", "政策", "返利", "动销"]
_PUSHY_WORDS = ["现在买", "赶紧", "马上", "最后", "名额", "必须", "今天", "立刻", "错过", "就剩", "限时"]
_RAPPORT_WORDS = ["您", "理解", "为您", "明白", "不急", "慢慢", "您看", "替您", "放心", "贴心"]


def _heuristic(utterance: str, has_objection: bool) -> SalesMoveAnalysis:
    text = utterance or ""
    value = min(1.0, 0.3 * sum(1 for w in _VALUE_WORDS if w in text) + min(len(text), 120) / 400)
    pushy = min(1.0, 0.4 * sum(1 for w in _PUSHY_WORDS if w in text))
    rapport = min(1.0, 0.3 * sum(1 for w in _RAPPORT_WORDS if w in text))
    addressed = has_objection and any(w in text for w in _OBJECTION_RESOLVE_WORDS)
    asked = ("?" in text) or ("？" in text) or any(w in text for w in ["吗", "呢", "您看", "如何", "怎么"])
    return SalesMoveAnalysis(
        value_provided=round(value, 3),
        addressed_objection=addressed,
        pushy=round(pushy, 3),
        rapport=round(rapport, 3),
        asked_question=asked,
    )


_EXTRACT_PROMPT = (
    "你是销售对话分析器。阅读销售的一句话，输出 JSON："
    '{"value_provided":0~1,"addressed_objection":true/false,'
    '"pushy":0~1,"rapport":0~1,"asked_question":true/false}。只输出 JSON。'
)


def analyze_sales_move(
    utterance: str, has_objection: bool, model: str | None = None, heuristic: bool = False
) -> SalesMoveAnalysis:
    gw = get_model_gateway()
    if heuristic or gw.is_placeholder:
        return _heuristic(utterance, has_objection)
    try:
        result = gw.chat(
            [
                ChatMessage(role="system", content=_EXTRACT_PROMPT),
                ChatMessage(role="user", content=utterance),
            ],
            app="practice",
            temperature=0.0,
            max_tokens=200,
            model=model,
        )
        data = json.loads(result.content)
        analysis = SalesMoveAnalysis(
            value_provided=float(data.get("value_provided", 0.0)),
            addressed_objection=bool(data.get("addressed_objection", False)),
            pushy=float(data.get("pushy", 0.0)),
            rapport=float(data.get("rapport", 0.0)),
            asked_question=bool(data.get("asked_question", False)),
        )
        # 若模型未感知到当前异议，但确有异议且文本含化解词，则兜底
        if has_objection and not analysis.addressed_objection:
            analysis.addressed_objection = any(w in (utterance or "") for w in _OBJECTION_RESOLVE_WORDS)
        return analysis
    except Exception:  # noqa: BLE001 - 解析失败回退启发式
        return _heuristic(utterance, has_objection)
