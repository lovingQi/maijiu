"""上下文记忆 [S2 · Checklist #13]

三级记忆：
- 短期：滑动窗口（最近 N 轮）
- 中期：滚动摘要（节点摘要）
- 长期：关键事件持久化（由 practice 写入 DB 的 session.summary / turns）
"""
from __future__ import annotations

from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage

WINDOW_SIZE = 8
SUMMARY_EVERY = 6  # 每累计多少轮刷新一次摘要


def window(history: list[dict], n: int = WINDOW_SIZE) -> list[dict]:
    return history[-n:]


def _fallback_summary(history: list[dict], prev_summary: str) -> str:
    lines = []
    for turn in history[-SUMMARY_EVERY:]:
        role = "客户" if turn.get("role") == "ai_customer" else "销售"
        content = (turn.get("content") or "").strip().replace("\n", " ")
        lines.append(f"{role}：{content[:40]}")
    new = "；".join(lines)
    merged = (prev_summary + "；" + new) if prev_summary else new
    return merged[-600:]  # 控制长度


def rolling_summary(
    history: list[dict], prev_summary: str = "", model: str | None = None, heuristic: bool = False
) -> str:
    """生成/更新对话摘要。占位/启发式用拼接截断；真实模型用 LLM 概括。"""
    gw = get_model_gateway()
    if heuristic or gw.is_placeholder or not history:
        return _fallback_summary(history, prev_summary)
    try:
        convo = "\n".join(
            f"{'客户' if t.get('role') == 'ai_customer' else '销售'}：{t.get('content', '')}"
            for t in history[-SUMMARY_EVERY:]
        )
        prompt = (
            "用一段话概括下面销售对练的关键进展（客户态度、已提异议、是否接近成交），"
            "不超过 120 字。\n"
            f"已有摘要：{prev_summary or '无'}\n新对话：\n{convo}"
        )
        result = gw.chat(
            [ChatMessage(role="user", content=prompt)],
            app="practice_summary",
            temperature=0.2,
            max_tokens=200,
            model=model,
        )
        return result.content.strip()[:600]
    except Exception:  # noqa: BLE001
        return _fallback_summary(history, prev_summary)


def should_refresh_summary(turn_count: int) -> bool:
    return turn_count > 0 and turn_count % SUMMARY_EVERY == 0
