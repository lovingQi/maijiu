"""ReAct 问答内核（基础版）[S2 · Checklist #12]

思考-行动-观察循环（一期单工具：检索）：
1) 思考：问答类问题需检索知识
2) 行动：调用检索工具
3) 观察：评估证据是否充分（知识守护）
4) 作答：基于证据生成，过内容安全
异常/证据不足均有兜底。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.agent.tools import retrieval_tool
from app.guardrails.guards import (
    build_grounded_system_prompt,
    has_sufficient_context,
    insufficient_context_reply,
)
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.safety.filter import get_content_safety


def answer_question(db: Session, question: str, top_k: int | None = None) -> dict:
    trace: list[dict] = []
    safety = get_content_safety()

    in_check = safety.check_input(question)
    if not in_check.allowed:
        return {
            "answer": "（系统提示：您的提问包含不当内容，请重新表述）",
            "grounded": False,
            "blocked": True,
            "sources": [],
            "trace": trace,
        }

    trace.append({"step": "think", "thought": "问答类问题，需检索知识库获取依据"})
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
        # 占位模式：抽取式回答（拼接最相关证据）
        answer = "根据资料：" + " ".join(contexts[:2])
        answer = answer[:400]
    else:
        messages = [
            ChatMessage(role="system", content=build_grounded_system_prompt(contexts)),
            ChatMessage(role="user", content=question),
        ]
        answer = gw.chat(messages, app="qa", temperature=0.3, max_tokens=600).content

    answer = safety.check_output(answer).filtered_text
    trace.append({"step": "answer", "grounded": True})

    sources = [
        {"chunk_id": r["chunk_id"], "item_id": r["item_id"], "title": r["title"]} for r in results
    ]
    return {"answer": answer, "grounded": True, "blocked": False, "sources": sources, "trace": trace}
