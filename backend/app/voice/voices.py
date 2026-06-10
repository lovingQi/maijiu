"""可用音色目录 [S5 · Checklist #25]

含中文多音色与西班牙口音音色（合同 §3.7）。实际音色 id 由所选 TTS 厂商决定，
这里维护对外展示与映射，上线前替换为厂商真实 voice id。
"""

VOICES = [
    {"id": "zh-female-warm", "name": "中文女声·亲和", "lang": "zh-CN"},
    {"id": "zh-male-steady", "name": "中文男声·沉稳", "lang": "zh-CN"},
    {"id": "zh-female-pro", "name": "中文女声·专业", "lang": "zh-CN"},
    {"id": "es-female-1", "name": "西班牙语女声", "lang": "es-ES"},
    {"id": "es-male-1", "name": "西班牙语男声", "lang": "es-ES"},
]

DEFAULT_VOICE = "zh-female-warm"

# 对外抽象音色 id -> 厂商真实 voice 串映射 [上线对接 SiliconFlow]
# 中文与西语均走 CosyVoice2 预置音色（fish-speech-1.5 仅余额计费且当前账户禁用，
# 经试听 CosyVoice2 西语可接受，故 es-* 统一映射到 CosyVoice2；如后续充值开通
# fish-speech-1.5，仅需把 es-* 改指 fishaudio/fish-speech-1.5:<voice> 即可）。
VENDOR_VOICE = {
    "zh-female-warm": "FunAudioLLM/CosyVoice2-0.5B:anna",
    "zh-male-steady": "FunAudioLLM/CosyVoice2-0.5B:alex",
    "zh-female-pro": "FunAudioLLM/CosyVoice2-0.5B:diana",
    "es-female-1": "FunAudioLLM/CosyVoice2-0.5B:bella",
    "es-male-1": "FunAudioLLM/CosyVoice2-0.5B:benjamin",
}


def resolve_voice(voice_id: str | None) -> str:
    """把对外抽象音色 id 解析为厂商真实 voice 串；未命中则原样返回。"""
    vid = voice_id or DEFAULT_VOICE
    return VENDOR_VOICE.get(vid, vid)


def pick_voice(gender: str | None, language: str | None) -> str:
    """按「语言 × 性别」选默认音色：用于未手动指定音色时与客户性别对齐。"""
    if language == "es":
        return "es-male-1" if gender == "male" else "es-female-1"
    return "zh-male-steady" if gender == "male" else "zh-female-warm"


def is_valid_voice(voice_id: str) -> bool:
    return any(v["id"] == voice_id for v in VOICES)
