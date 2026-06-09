"""语音对练编排 [S5 · Checklist #26,27]

ASR(语音->文字) -> 复用陪练编排(文字) -> TTS(文字->语音)。
任一语音环节不可用时降级为文字（#27）。
WebSocket 场景下自管 DB 会话。
"""
from __future__ import annotations

import base64

from app.db.session import SessionLocal
from app.practice import service as practice_service
from app.voice.asr import ASRUnavailable, get_asr_provider
from app.voice.tts import get_tts_provider
from app.voice.voices import DEFAULT_VOICE, VOICES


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


def synthesize_b64(text: str, voice: str | None = None) -> str | None:
    """文字 -> 音频(base64)。占位/失败返回 None（降级为纯文字）。"""
    audio = get_tts_provider().synthesize(text, voice)
    return base64.b64encode(audio).decode("ascii") if audio else None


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


def practice_turn(session_id: int, text: str, reveal: bool = False) -> dict:
    with SessionLocal() as db:
        return practice_service.handle_turn(db, session_id, text, reveal=reveal)
