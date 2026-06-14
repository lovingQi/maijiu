"""AI 销售建议生成 [新功能：陪练教练]

陪练时为【销售】生成可直接发给客户的话术候选：
- 依据：本通对话历史 + 客户最新表现/隐藏状态 + 知识库卖点
  （以"客户最新发言 + 当前异议"为检索 query）。
- 占位 / 检索失败 / 生成失败 / 无 tool_call：返回空列表（前端静默不显示）。
"""
from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.memory.memory import window
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.persona import registry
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


_STR_LITERAL = re.compile(r'"(?:[^"\\]|\\.)*"')


def _salvage_suggestions(raw: str) -> list[str]:
    """从不合法/不完整的 arguments 文本里宽松抢救 suggestions。

    适配模型偶发返回非法/未闭合 JSON 的情况：定位 "suggestions" 键后的片段，
    逐个解析其中的 JSON 字符串字面量，即便整段无法 json.loads，也能把已生成的
    话术逐条救回来。
    """
    if not raw:
        return []
    idx = raw.find('"suggestions"')
    segment = raw[idx:] if idx != -1 else raw
    out: list[str] = []
    for m in _STR_LITERAL.finditer(segment):
        lit = m.group(0)
        if lit == '"suggestions"':
            continue
        try:
            s = json.loads(lit)
        except json.JSONDecodeError:
            continue
        s = str(s).strip()
        if s:
            out.append(s)
    return out


def _attempt(
    gw,
    messages: list[ChatMessage],
    *,
    n: int,
    model: str | None,
    thinking: bool,
    max_tokens: int,
    session_id: int,
) -> list[str]:
    """一次模型调用 + 解析 + 容错抢救；失败返回空列表。"""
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
        logger.warning(f"[coach] 建议生成调用失败 session={session_id}: {e!r}")
        return []

    for call in result.tool_calls:
        if call.name != "submit_suggestions":
            continue
        raw = call.args.get("suggestions")
        if isinstance(raw, str):
            # 模型偶发不守 schema：把数组写成字符串。先尝试按 JSON 数组解析，
            # 否则当作单条话术，避免 for ch in str 被逐字符拆解。
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None
            items = parsed if isinstance(parsed, list) else [raw]
            logger.warning(
                f"[coach] suggestions 为字符串而非数组 session={session_id}，"
                f"已规范化 n={len(items)}"
            )
        elif isinstance(raw, (list, tuple)):
            items = list(raw)
        else:
            items = []
        out = [str(s).strip() for s in items if str(s).strip()]
        if out:
            logger.info(
                f"[coach] 建议生成成功 session={session_id} n={len(out)} "
                f"ctok={result.usage.completion_tokens}"
            )
            return out[:n]
        # 标准解析为空：从原始 arguments 文本宽松抢救已生成的话术
        salvaged = _salvage_suggestions(call.raw_args)
        if salvaged:
            logger.warning(
                f"[coach] 标准解析为空，容错抢救成功 session={session_id} "
                f"n={len(salvaged)} ctok={result.usage.completion_tokens} "
                f"finish={result.finish_reason}"
            )
            return salvaged[:n]
        logger.warning(
            f"[coach] 工具返回空建议 session={session_id} "
            f"ctok={result.usage.completion_tokens} finish={result.finish_reason} "
            f"args_keys={list(call.args.keys())} "
            f"raw_args_head={call.raw_args[:500]!r} content_head={result.content[:120]!r}"
        )
        return []
    logger.warning(
        f"[coach] 未获得有效 tool_call session={session_id} "
        f"ncalls={len(result.tool_calls)} ctok={result.usage.completion_tokens} "
        f"finish={result.finish_reason} content_head={result.content[:120]!r}"
    )
    return []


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
    scene = registry.get_scene(persona.get("scene", ""))
    pers = registry.get_personality(persona.get("personality", ""))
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
    # 首次 + 重试 1 次：偶发空结果（多为 JSON 解析失败）再给一次机会；
    # 复用同一 messages，不重复 RAG 检索，且建议本就异步于客户回复，不拖慢对话。
    for attempt in range(2):
        out = _attempt(
            gw,
            messages,
            n=n,
            model=model,
            thinking=thinking,
            max_tokens=max_tokens,
            session_id=session.id,
        )
        if out:
            return out
        if attempt == 0:
            logger.info(f"[coach] 建议为空，重试一次 session={session.id}")
    return []
