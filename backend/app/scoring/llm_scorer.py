"""评分 LLM 通道（"规则 + LLM + 取证"中的 LLM 部分）[R1 · D3]

让模型依据真实对话表现，对每个维度在 0~100 给整数分并附简短理由。
无 Key（占位网关）或解析失败时返回空字典，上层回退纯规则评分。
"""
from __future__ import annotations

import json

from app.core.logging import logger
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage


def llm_score(conversation_text: str, dimensions: list[dict]) -> dict[str, dict]:
    """返回 {dimension_key: {"score": float(0~100), "reason": str}}；不可用时为 {}。"""
    if not conversation_text.strip() or not dimensions:
        return {}
    gw = get_model_gateway()
    if gw.is_placeholder:
        return {}

    dim_lines = "\n".join(f"- {d['key']}（{d['name']}）" for d in dimensions)
    sys = ChatMessage(
        role="system",
        content=(
            "你是销售陪练评分专家。请依据销售人员在对话中的真实表现，"
            "对每个评分维度给出 0~100 的整数分与不超过30字的中文理由。"
            "严格只输出 JSON，格式：{\"维度key\": {\"score\": 数字, \"reason\": \"理由\"}}。"
        ),
    )
    user = ChatMessage(
        role="user",
        content=f"评分维度：\n{dim_lines}\n\n销售对练记录：\n{conversation_text[:4000]}",
    )
    try:
        result = gw.chat([sys, user], app="scoring", temperature=0.2, max_tokens=800)
        data = _parse_json(result.content)
    except Exception as e:  # noqa: BLE001 - LLM 评分不得影响主流程
        logger.warning(f"LLM 评分失败，回退纯规则：{e}")
        return {}

    out: dict[str, dict] = {}
    valid_keys = {d["key"] for d in dimensions}
    for key, val in (data or {}).items():
        if key not in valid_keys or not isinstance(val, dict):
            continue
        try:
            score = float(val.get("score"))
        except (TypeError, ValueError):
            continue
        out[key] = {
            "score": max(0.0, min(100.0, score)),
            "reason": str(val.get("reason", ""))[:60],
        }
    return out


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
