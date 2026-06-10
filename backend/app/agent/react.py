"""ReAct 问答编排 [S2 · Checklist #12 / R3 · D1]

- 真实 LLM（支持 tool calling）：走 LangGraph create_react_agent，智能体自主
  调用检索/记忆/状态工具完成"思考-行动-观察-作答"。
- 占位/异常：降级为确定性 ReAct（先检索 -> 知识守护 -> 抽取式作答）。
两条路径统一过输入/输出内容安全与"证据不足"兜底。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent.tools import retrieval_tool
from app.core.logging import logger
from app.guardrails.guards import (
    build_grounded_system_prompt,
    has_sufficient_context,
    insufficient_context_reply,
)
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.safety.filter import get_content_safety


def answer_question(
    db: Session,
    question: str,
    top_k: int | None = None,
    model: str | None = None,
    thinking: bool = False,
) -> dict:
    from app.cache import semantic_cache

    safety = get_content_safety()

    in_check = safety.check_input(question)
    if not in_check.allowed:
        return {
            "answer": "（系统提示：您的提问包含不当内容，请重新表述）",
            "grounded": False,
            "blocked": True,
            "sources": [],
            "trace": [],
        }

    cached = semantic_cache.get_cached_answer(question, top_k)
    if cached is not None:
        return cached

    gw = get_model_gateway()
    result: dict | None = None
    if not gw.is_placeholder:
        try:
            result = _answer_with_langgraph(db, question, top_k, safety, model, thinking)
        except Exception as e:  # noqa: BLE001 - 智能体异常时降级确定性 ReAct
            logger.warning(f"LangGraph 智能体失败，降级确定性 ReAct：{e}")
    if result is None:
        result = _answer_deterministic(db, question, top_k, safety, model, thinking)

    _trace_qa(question, result)
    if result.get("grounded") and not result.get("blocked"):
        semantic_cache.cache_answer(question, top_k, result)
    return result


def _trace_qa(question: str, result: dict) -> None:
    try:
        from app.observability.langfuse_client import record_event

        record_event(
            name="qa.answer",
            input_payload=question,
            output_payload=result.get("answer", ""),
            metadata={
                "grounded": result.get("grounded"),
                "blocked": result.get("blocked"),
                "sources": len(result.get("sources", [])),
            },
        )
    except Exception:  # noqa: BLE001 - 追踪不得影响主流程
        pass


def _answer_with_langgraph(db: Session, question: str, top_k, safety, model=None, thinking=False) -> dict:
    from app.agent.graph import run_qa_agent

    trace = [{"step": "think", "thought": "调用 LangGraph ReAct 智能体（工具：检索/记忆/状态）"}]
    out = run_qa_agent(db, question, top_k, model, thinking)
    results = out.get("sources", [])
    trace.append({"step": "act", "tool": "retrieve", "observed": len(results)})

    contexts = [r["content"] for r in results]
    if not contexts or not has_sufficient_context(contexts):
        trace.append({"step": "observe", "result": "证据不足"})
        return {
            "answer": insufficient_context_reply(),
            "grounded": False,
            "blocked": False,
            "sources": [],
            "trace": trace,
        }

    answer = safety.check_output(out.get("answer") or "").filtered_text
    trace.append({"step": "answer", "grounded": True})
    sources = [
        {"chunk_id": r["chunk_id"], "item_id": r["item_id"], "title": r["title"]} for r in results
    ]
    return {"answer": answer, "grounded": True, "blocked": False, "sources": sources, "trace": trace}


def _answer_deterministic(db: Session, question: str, top_k, safety, model=None, thinking=False) -> dict:
    trace = [{"step": "think", "thought": "问答类问题，需检索知识库获取依据（确定性兜底）"}]
    results = retrieval_tool(db, question, top_k)
    trace.append({"step": "act", "tool": "retrieval", "observed": len(results)})

    contexts = [r["content"] for r in results]
    if not has_sufficient_context(contexts):
        trace.append({"step": "observe", "result": "证据不足"})
        return {
            "answer": insufficient_context_reply(),
            "grounded": False,
            "blocked": False,
            "sources": [],
            "trace": trace,
        }

    gw = get_model_gateway()
    if gw.is_placeholder:
        answer = ("根据资料：" + " ".join(contexts[:2]))[:400]
    else:
        messages = [
            ChatMessage(role="system", content=build_grounded_system_prompt(contexts)),
            ChatMessage(role="user", content=question),
        ]
        from app.core.config import get_settings

        max_tokens = get_settings().llm_think_max_tokens if thinking else 600
        answer = gw.chat(
            messages, app="qa", temperature=0.3, max_tokens=max_tokens, model=model, thinking=thinking
        ).content

    answer = safety.check_output(answer).filtered_text
    trace.append({"step": "answer", "grounded": True})
    sources = [
        {"chunk_id": r["chunk_id"], "item_id": r["item_id"], "title": r["title"]} for r in results
    ]
    return {"answer": answer, "grounded": True, "blocked": False, "sources": sources, "trace": trace}
