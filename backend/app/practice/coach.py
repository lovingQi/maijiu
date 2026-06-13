"""AI 销售建议生成 [新功能：陪练教练]

陪练时为【销售】生成可直接发给客户的话术候选：
- 依据：本通对话历史 + 客户最新表现/隐藏状态 + 知识库卖点
  （以"客户最新发言 + 当前异议"为检索 query）。
- 占位 / 检索失败 / 生成失败 / 无 tool_call：返回空列表（前端静默不显示）。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.memory.memory import window
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.persona.catalog import PERSONALITIES, SCENES
from app.practice.models import PracticeSession, Turn
from app.retrieval.service import hybrid_search

_SUGGEST_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_suggestions",
        "description": "提交若干条可直接发给客户的销售话术建议。",
        "parameters": {
            "type": "object",
            "properties": {
                "suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "每条为一句可直接发送的销售话术，简短口语化、角度各异",
                }
            },
            "required": ["suggestions"],
        },
    },
}


def _history(db: Session, session_id: int) -> list[dict]:
    rows = db.execute(
        select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
    ).scalars().all()
    return [{"role": t.role, "content": t.content} for t in rows]


def generate_sales_suggestions(
    db: Session,
    session: PracticeSession,
    *,
    n: int = 3,
    model: str | None = None,
    thinking: bool = False,
) -> list[str]:
    """生成 n 条销售话术建议；不可用时返回空列表（调用方据此静默处理）。"""
    gw = get_model_gateway()
    if gw.is_placeholder:
        return []

    history = _history(db, session.id)
    last_customer = next(
        (h["content"] for h in reversed(history) if h["role"] == "ai_customer"), ""
    )
    st = session.hidden_state or {}
    objection_stack = st.get("objection_stack", []) or []

    # RAG 检索 query：客户最新发言 +（如有）栈顶异议
    query = last_customer
    if objection_stack:
        query = f"{last_customer} {objection_stack[-1]}".strip()
    try:
        hits = hybrid_search(db, query, 3) if query else []
    except Exception as e:  # noqa: BLE001 - 检索失败则无知识上下文
        logger.warning(f"[coach] RAG 检索失败 session={session.id}: {e!r}")
        hits = []
    knowledge = "\n".join(f"- {h['title']}：{h['content']}" for h in hits)

    persona = session.persona or {}
    display_name = persona.get("display_name", "客户")
    scene = SCENES.get(persona.get("scene", ""))
    pers = PERSONALITIES.get(persona.get("personality", ""))
    language = persona.get("language", "zh")
    lang_req = "用西班牙语输出每条话术。" if language == "es" else "用简体中文输出每条话术。"

    system_prompt = (
        "你是一名资深酒类销售教练，正在手把手指导一名【销售】与客户沟通。\n"
        f"客户画像：{scene.context if scene else ''}；性格：{pers.description if pers else ''}。\n"
        f"客户称呼：{display_name}（如需在话术中称呼对方，请统一使用与此一致的尊称，"
        "例如「刘先生」可称『刘先生/刘总』，切勿编造其他姓氏）。\n"
        f"客户当前状态：信任={st.get('trust')} 情绪={st.get('emotion')} "
        f"购买意愿={st.get('purchase_intent')}；未化解异议：{objection_stack or '无'}。\n"
        + (
            f"可参考的产品卖点资料：\n{knowledge}\n"
            if knowledge
            else "（暂无可参考的产品资料，请以一名专业卖酒销售的常识与经验作答）\n"
        )
        + f"请基于以上信息和对话，为【销售】给出 {n} 条可直接发给客户的话术建议："
        "每条简短口语化、角度各不相同（如讲价值/化解异议/共情促成），"
        "只给可直接说出口的话术本身，不要编号、不要解释原因。"
        f"{lang_req}必须通过调用 submit_suggestions 工具提交这些话术。"
    )

    recent = window(history)
    convo_text = "\n".join(
        f"{'客户' if h['role'] == 'ai_customer' else '销售'}：{h['content']}" for h in recent
    )
    user_prompt = (
        f"【最近对话】\n{convo_text or '（暂无）'}\n\n"
        f"客户最新一句：{last_customer or '（尚未开口）'}\n请给销售 {n} 条可直接发送的回复话术。"
    )
    messages = [
        ChatMessage(role="system", content=system_prompt),
        ChatMessage(role="user", content=user_prompt),
    ]

    from app.core.config import get_settings

    max_tokens = get_settings().llm_think_max_tokens if thinking else 400
    try:
        result = gw.chat(
            messages,
            app="practice_coach",
            temperature=0.8,
            max_tokens=max_tokens,
            model=model,
            thinking=thinking,
            tools=[_SUGGEST_TOOL],
            tool_choice={"type": "function", "function": {"name": "submit_suggestions"}},
        )
    except Exception as e:  # noqa: BLE001 - 生成失败静默兜底
        logger.warning(f"[coach] 建议生成调用失败 session={session.id}: {e!r}")
        return []

    for call in result.tool_calls:
        if call.name == "submit_suggestions":
            raw = call.args.get("suggestions") or []
            out = [str(s).strip() for s in raw if str(s).strip()]
            if out:
                logger.info(
                    f"[coach] 建议生成成功 session={session.id} n={len(out)} "
                    f"ctok={result.usage.completion_tokens}"
                )
            else:
                logger.warning(
                    f"[coach] 工具返回空建议 session={session.id} "
                    f"ctok={result.usage.completion_tokens} args_keys={list(call.args.keys())}"
                )
            return out[:n]
    logger.warning(
        f"[coach] 未获得有效 tool_call session={session.id} "
        f"ncalls={len(result.tool_calls)} ctok={result.usage.completion_tokens} "
        f"content_head={result.content[:120]!r}"
    )
    return []
