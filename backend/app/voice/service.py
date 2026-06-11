"""语音对练编排 [S5 · Checklist #26,27 / R7 · D7]

ASR(语音->文字) -> 复用陪练编排(文字) -> 句级流式 TTS(文字->语音)。
任一语音环节不可用时降级为文字（#27）。
WebSocket 场景下自管 DB 会话；流式合成实现首音前置。
"""
from __future__ import annotations

import asyncio
import base64
import re
from collections.abc import AsyncIterator

from app.db.session import SessionLocal
from app.practice import service as practice_service
from app.voice.asr import ASRUnavailable, get_asr_provider
from app.voice.tts import get_tts_provider
from app.voice.voices import DEFAULT_VOICE, VOICES, pick_voice

_SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?；;\n])")
# 括号内的神态/动作/心理描写（中英文括号）；仅用于朗读剥离，不影响展示文本
_STAGE_DIR = re.compile(r"[（(][^）)]*[）)]")


def voice_status() -> dict:
    asr = get_asr_provider()
    tts = get_tts_provider()
    return {
        "asr_ready": not asr.is_placeholder,
        "tts_ready": not tts.is_placeholder,
        "voices": VOICES,
        "default_voice": DEFAULT_VOICE,
    }


def transcribe(audio_b64: str, audio_format: str = "webm") -> str:
    """音频(base64) -> 文字。ASR 不可用时抛 ASRUnavailable（触发降级）。"""
    audio = base64.b64decode(audio_b64)
    return get_asr_provider().transcribe(audio, audio_format)


def transcribe_bytes(audio: bytes, audio_format: str = "webm") -> str:
    """音频字节 -> 文字。ASR 不可用时抛 ASRUnavailable（触发降级）。"""
    return get_asr_provider().transcribe(audio, audio_format)


def synthesize_b64(text: str, voice: str | None = None, style: dict | None = None) -> str | None:
    """文字 -> 音频(base64)。占位/失败返回 None（降级为纯文字）。"""
    audio = get_tts_provider().synthesize(text, voice, style)
    return base64.b64encode(audio).decode("ascii") if audio else None


def split_sentences(text: str) -> list[str]:
    """按中英文句末标点切句（纯逻辑，可单测），用于句级流式合成。"""
    parts = _SENTENCE_SPLIT.split(text or "")
    return [p.strip() for p in parts if p.strip()]


def strip_stage_directions(text: str) -> str:
    """去掉中英文括号内的神态/动作/心理描写（仅用于朗读，不影响展示文本）。"""
    cleaned = _STAGE_DIR.sub("", text or "")
    return re.sub(r"\s{2,}", " ", cleaned).strip()


async def stream_tts_b64(
    text: str, voice: str | None = None, style: dict | None = None
) -> AsyncIterator[str]:
    """剥离括号后按句整段合成，逐句产出 base64(MP3)；占位/失败时不产出（降级文字）。

    每条 yield = 一段可独立播放的整句 MP3，前端按到达顺序排队边到边播放（首句即出声）。
    """
    tts = get_tts_provider()
    clean = strip_stage_directions(text)
    sentences = split_sentences(clean) or ([clean] if clean.strip() else [])
    for sentence in sentences:
        audio = await asyncio.to_thread(tts.synthesize, sentence, voice, style)
        if audio:
            yield base64.b64encode(audio).decode("ascii")


def start_session(scene_key: str | None, user_id: str | None = None, seed: int | None = None) -> dict:
    with SessionLocal() as db:
        s = practice_service.start_session(db, scene_key, user_id, seed)
        persona = s.persona or {}
        return {
            "session_id": s.id,
            "display_name": persona.get("display_name"),
            "scene_name": persona.get("scene_name"),
            "personality_name": persona.get("personality_name"),
        }


def voice_for_session(session_id: int, voice: str | None) -> str | None:
    """未手动指定音色时，按会话客户的性别+语言返回默认音色（与角色性别对齐）。"""
    if voice:
        return voice
    with SessionLocal() as db:
        s = practice_service.get_session(db, session_id)
        persona = (s.persona if s else {}) or {}
    if not persona:
        return None
    return pick_voice(persona.get("gender"), persona.get("language"))


def build_tts_style(session_id: int, strategy: str | None) -> dict:
    """按会话当前情绪 + 当轮策略 + 语言生成 TTS 语气参数（instruct/speed/gain）。"""
    from app.voice.emotion import tts_style

    with SessionLocal() as db:
        s = practice_service.get_session(db, session_id)
        state = (s.hidden_state if s else {}) or {}
        persona = (s.persona if s else {}) or {}
    emotion = int(state.get("emotion", 50))
    return tts_style(emotion, strategy, persona.get("language", "zh"))


def practice_turn(
    session_id: int,
    text: str,
    reveal: bool = False,
    model: str | None = None,
    thinking: bool = False,
    heuristic: bool = False,
) -> dict:
    with SessionLocal() as db:
        return practice_service.handle_turn(
            db, session_id, text, reveal=reveal, model=model, thinking=thinking, heuristic=heuristic
        )
