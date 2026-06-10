"""语音对练编排 [S5 · Checklist #26,27 / R7 · D7]

ASR(语音->文字) -> 复用陪练编排(文字) -> 句级流式 TTS(文字->语音)。
任一语音环节不可用时降级为文字（#27）。
WebSocket 场景下自管 DB 会话；流式合成实现首音前置。
"""
from __future__ import annotations

import base64
import re
from collections.abc import AsyncIterator

from app.db.session import SessionLocal
from app.practice import service as practice_service
from app.voice.asr import ASRUnavailable, get_asr_provider
from app.voice.tts import get_tts_provider
from app.voice.voices import DEFAULT_VOICE, VOICES, pick_voice

_SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?；;\n])")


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


def synthesize_b64(text: str, voice: str | None = None) -> str | None:
    """文字 -> 音频(base64)。占位/失败返回 None（降级为纯文字）。"""
    audio = get_tts_provider().synthesize(text, voice)
    return base64.b64encode(audio).decode("ascii") if audio else None


def split_sentences(text: str) -> list[str]:
    """按中英文句末标点切句（纯逻辑，可单测），用于句级流式合成。"""
    parts = _SENTENCE_SPLIT.split(text or "")
    return [p.strip() for p in parts if p.strip()]


async def stream_tts_b64(text: str, voice: str | None = None) -> AsyncIterator[str]:
    """按句流式合成，逐块产出 base64 音频；占位/失败时不产出任何块（降级文字）。"""
    tts = get_tts_provider()
    sentences = split_sentences(text) or ([text] if text.strip() else [])
    for sentence in sentences:
        async for chunk in tts.synthesize_stream(sentence, voice):
            if chunk:
                yield base64.b64encode(chunk).decode("ascii")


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
