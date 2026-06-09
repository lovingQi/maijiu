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


def is_valid_voice(voice_id: str) -> bool:
    return any(v["id"] == voice_id for v in VOICES)
