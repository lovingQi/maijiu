"""战报 AI 教练点评通道（总评 + 改进建议）。

仅在生成战报时调用一次；无 Key（占位网关）或解析失败时返回 None，前端不展示该卡。
"""
from __future__ import annotations

import json

from app.core.logging import logger
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage


def generate_coach_review(
    conversation_text: str, results: list[dict], outcome: str | None
) -> dict | None:
    """产出 {"review": 总评, "suggestions": [建议...]}；不可用时返回 None。"""
    if not conversation_text.strip():
        return None
    gw = get_model_gateway()
    if gw.is_placeholder:
        return None

    dim_lines = "\n".join(f"- {r['dimension_name']}：{r['score']} 分" for r in results)
    outcome_cn = {"deal": "成交", "no_deal": "未成交", "undecided": "未决"}.get(outcome or "", "未决")
    sys = ChatMessage(
        role="system",
        content=(
            "你是资深销售陪练教练。基于销售对练记录与各维度得分，"
            "给出针对销售人员的复盘点评与可落地的改进建议。"
            "严格只输出 JSON，格式："
            '{"review": "不超过120字的总评", "suggestions": ["建议1", "建议2", "建议3"]}。'
        ),
    )
    user = ChatMessage(
        role="user",
        content=(
            f"本局结果：{outcome_cn}\n各维度得分：\n{dim_lines}\n\n"
            f"对练记录：\n{conversation_text[:4000]}"
        ),
    )
    try:
        result = gw.chat([sys, user], app="scoring_review", temperature=0.3, max_tokens=500)
        data = _parse_json(result.content)
    except Exception as e:  # noqa: BLE001 - 点评不得影响主流程
        logger.warning(f"AI 教练点评失败，跳过：{e}")
        return None

    review = str(data.get("review", "")).strip()
    suggestions = [str(s).strip() for s in (data.get("suggestions") or []) if str(s).strip()]
    if not review and not suggestions:
        return None
    return {"review": review[:300], "suggestions": suggestions[:5]}


def _parse_json(text: str) -> dict:
    """从可能带 ```json 围栏或前后缀的文本里提取首个 JSON 对象。"""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text[:4].lower() == "json":
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}
