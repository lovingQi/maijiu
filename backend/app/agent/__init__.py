"""智能体内核模块 [S2 · Checklist #12 / R3 · D1]

职责：ReAct 思考-行动-观察循环 + 工具注册表（检索/记忆/状态）+ 异常兜底。
基于 LangGraph（create_react_agent）实现；占位/异常时降级确定性 ReAct。
"""
