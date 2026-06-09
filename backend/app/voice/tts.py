"""流式 TTS 适配器 [S5 · Checklist #25]

- CloudTTS：云端语音合成（多音色 + 西语，通用占位，上线按所选厂商[Azure/火山]适配）
- PlaceholderTTS：无 Key 时占位（不产音频，回复仅文字）
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod

import httpx

from app.voice.voices import DEFAULT_VOICE


class TTSProvider(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        """文本 -> 音频字节；占位实现返回 None（表示无音频，需降级文字）。"""


class CloudTTS(TTSProvider):
    def __init__(self, api_key: str, base_url: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    @property
    def is_placeholder(self) -> bool:
        return False

    def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        try:
            resp = httpx.post(
                f"{self._base_url}/audio/speech",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": os.getenv("TTS_MODEL", ""),
                    "input": text,
                    "voice": voice or DEFAULT_VOICE,
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.content
        except Exception:  # noqa: BLE001 - 合成失败则降级为纯文字
            return None


class PlaceholderTTS(TTSProvider):
    @property
    def is_placeholder(self) -> bool:
        return True

    def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        return None


_tts: TTSProvider | None = None


def get_tts_provider() -> TTSProvider:
    global _tts
    if _tts is None:
        key = os.getenv("TTS_API_KEY", "")
        url = os.getenv("TTS_BASE_URL", "")
        _tts = CloudTTS(key, url) if (key and url) else PlaceholderTTS()
    return _tts
