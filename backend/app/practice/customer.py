"""AI 客户回复生成 [S2 · 支撑 #16]

- 配置真实 LLM 时：按人设/状态/策略构造提示词生成回复，并过人设守护。
- 占位模式：按策略+性格输出确定性兜底话术（可测试、可演示）。
"""
from __future__ import annotations

from app.guardrails.guards import validate_in_character
from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage
from app.persona import registry
from app.practice.state import HiddenState, StateCalibration, Strategy, calibration_from_tool_args

_CALIBRATION_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_customer_turn",
        "description": "提交本轮客户口语回复，并按“相对你上一句”的变化给出三项状态的方向与强度。",
        "parameters": {
            "type": "object",
            "properties": {
                "reply": {"type": "string", "description": "客户的口语回复正文（1~3句，不含括号动作/心理描写）"},
                "trust_dir": {"type": "string", "enum": ["up", "flat", "down"], "description": "信任相对上一句的变化方向"},
                "trust_str": {"type": "number", "description": "信任变化强度，0~1小数"},
                "emotion_dir": {"type": "string", "enum": ["up", "flat", "down"], "description": "情绪相对上一句的变化方向"},
                "emotion_str": {"type": "number", "description": "情绪变化强度，0~1小数"},
                "intent_dir": {"type": "string", "enum": ["up", "flat", "down"], "description": "购买意愿相对上一句的变化方向"},
                "intent_str": {"type": "number", "description": "购买意愿变化强度，0~1小数"},
            },
            "required": [
                "reply", "trust_dir", "trust_str", "emotion_dir", "emotion_str", "intent_dir", "intent_str",
            ],
        },
    },
}

# 占位兜底话术：策略 -> 话术模板
_CANNED = {
    Strategy.cooperate: "嗯，你说的有点道理，我再听听看。",
    Strategy.hard_bargain: "这个价格我可接受不了，别家比你们划算多了。",
    Strategy.yield_: "听你这么一说我确实有点心动了，再给点优惠我就定。",
}


def _persona_system_prompt(persona: dict) -> str:
    scene = registry.get_scene(persona.get("scene", ""))
    pers = registry.get_personality(persona.get("personality", ""))
    scene_ctx = scene.context if scene else ""
    pers_desc = pers.description if pers else ""
    pers_style = pers.style if pers else ""
    language = persona.get("language", "zh")
    lang_req = (
        "请始终使用西班牙语（Español）与销售交流，不要使用中文。"
        if language == "es"
        else "请始终使用简体中文与销售交流。"
    )
    return (
        f"你在扮演一位酒类销售场景中的【客户】，姓名{persona.get('display_name', '客户')}。\n"
        f"场景：{scene_ctx}\n"
        f"性格：{pers_desc} 说话风格：{pers_style}\n"
        f"{lang_req}\n"
        "要求：①始终以客户身份对话，绝不承认自己是AI或语言模型；"
        "②回复简短口语化（1~2句为主、必要时3句）；③根据销售表现自然表现出态度变化；"
        "④不要输出括号()或（）内的动作、神态、心理描写，直接说话；"
        "⑤你必须通过调用 submit_customer_turn 工具来回复：把口语回复放进 reply，"
        "并按“相对你上一句的变化”给出客户对【信任/情绪/购买意愿】的方向（up/flat/down）与强度（0~1小数）。"
    )


def _canned_reply(persona: dict, state: HiddenState, strategy: Strategy) -> str:
    pers = registry.get_personality(persona.get("personality", ""))
    style_tag = f"（{pers.name}）" if pers else ""
    if strategy == Strategy.object and state.objection_stack:
        return f"{state.objection_stack[-1]}。{style_tag}"
    return _CANNED.get(strategy, _CANNED[Strategy.cooperate]) + style_tag


def generate_customer_reply(
    persona: dict,
    state: HiddenState,
    strategy: Strategy,
    history: list[dict],
    sales_utterance: str,
    model: str | None = None,
    thinking: bool = False,
) -> tuple[str, StateCalibration | None]:
    gw = get_model_gateway()
    if gw.is_placeholder:
        return _canned_reply(persona, state, strategy), None

    strategy_hint = {
        Strategy.cooperate: "保持配合，顺着话题但仍有保留。",
        Strategy.hard_bargain: "态度强硬地刁难、压价或质疑。",
        Strategy.object: f"提出异议：{state.objection_stack[-1] if state.objection_stack else '对价格/品质表示担忧'}。",
        Strategy.yield_: "表现出松动，接近成交但希望再要点好处。",
    }[strategy]

    # 注：本轮策略并入开头 system；不可在 user/assistant 之后再放 system，
    # 否则 Qwen3.5 等模型会报 "System message must be at the beginning."（400）。
    system_prompt = _persona_system_prompt(persona) + f"\n【本轮策略】{strategy_hint}"
    messages = [ChatMessage(role="system", content=system_prompt)]
    for turn in history[-8:]:  # 滑动窗口
        role = "assistant" if turn.get("role") == "ai_customer" else "user"
        messages.append(ChatMessage(role=role, content=turn.get("content", "")))
    messages.append(ChatMessage(role="user", content=sales_utterance))

    from app.core.config import get_settings

    max_tokens = get_settings().llm_think_max_tokens if thinking else 420
    result = gw.chat(
        messages,
        app="practice",
        temperature=0.8,
        max_tokens=max_tokens,
        model=model,
        thinking=thinking,
        tools=[_CALIBRATION_TOOL],
        tool_choice={"type": "function", "function": {"name": "submit_customer_turn"}},
    )

    reply = ""
    calibration: StateCalibration | None = None
    for call in result.tool_calls:
        if call.name == "submit_customer_turn":
            reply = str(call.args.get("reply", ""))
            calibration = calibration_from_tool_args(call.args)
            break
    if not reply:  # 模型未走工具（不支持/抖动/降级 Echo）：回退正文，纯状态机兜底
        reply = result.content
        calibration = None

    _, cleaned = validate_in_character(reply)
    return cleaned, calibration
