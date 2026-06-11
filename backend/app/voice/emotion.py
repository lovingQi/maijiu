"""TTS 情绪/语气映射（规则法，不调用 LLM）。

依据客户隐藏情绪 emotion(0~100) 与当轮策略 strategy，产出 TTS 语气参数：
- instruct：拼到 input 前 + <|endofprompt|>，控制 CosyVoice2 的情绪/语气
- speed：语速(0.25~4.0)
- gain：音量增益(dB, -10~10)
按 persona 语言给中/西两套 instruct 文案。
"""
from __future__ import annotations

# 语气文案：language -> 档位 -> 自然语言指令
_INSTRUCT = {
    "zh": {
        "hard": "请用强硬、不耐烦、略带不满的语气说",
        "object": "请用带着质疑和顾虑的语气说",
        "yield": "请用有些心动、语气松动而热情的语气说",
        "warm": "请用友好、轻松愉快的语气说",
        "cold": "请用冷淡、提不起兴趣的语气说",
        "calm": "请用平和自然的语气说",
    },
    "es": {
        "hard": "Por favor, habla en un tono firme e impaciente",
        "object": "Por favor, habla en un tono de duda y preocupación",
        "yield": "Por favor, habla en un tono interesado y cordial",
        "warm": "Por favor, habla en un tono amable y alegre",
        "cold": "Por favor, habla en un tono frío y desinteresado",
        "calm": "Por favor, habla en un tono natural y tranquilo",
    },
}


def tts_style(emotion: int, strategy: str | None, language: str = "zh") -> dict:
    """按情绪与策略返回 {instruct, speed, gain}。strategy 主导，cooperate 看 emotion 分档。"""
    table = _INSTRUCT["es" if language == "es" else "zh"]
    if strategy == "hard_bargain":
        key, speed, gain = "hard", 1.1, 2
    elif strategy == "object":
        key, speed, gain = "object", 1.0, 0
    elif strategy == "yield":
        key, speed, gain = "yield", 1.0, 1
    else:  # cooperate / 未知：按情绪分档
        if emotion >= 65:
            key, speed, gain = "warm", 1.05, 1
        elif emotion <= 35:
            key, speed, gain = "cold", 0.95, 0
        else:
            key, speed, gain = "calm", 1.0, 0
    return {"instruct": table[key], "speed": float(speed), "gain": int(gain)}
