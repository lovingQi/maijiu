"""流式 TTS 适配器 [S5 · Checklist #25 / R7 · D7]

- CloudTTS：云端语音合成（多音色 + 西语，OpenAI 兼容 /audio/speech；支持流式分块）
- PlaceholderTTS：无 Key 时占位（不产音频，回复仅文字）

流式：synthesize_stream 边合成边产出音频分块，配合句级切分实现首音前置。
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from app.voice.voices import resolve_voice


class TTSProvider(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        """文本 -> 音频字节；占位实现返回 None（表示无音频，需降级文字）。"""

    @abstractmethod
    def synthesize_stream(
        self, text: str, voice: str | None = None
    ) -> AsyncIterator[bytes]:
        """文本 -> 流式音频分块；占位实现不产出任何块。"""
        ...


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
                    "voice": resolve_voice(voice),
                    "response_format": "wav",
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.content
        except Exception:  # noqa: BLE001 - 合成失败则降级为纯文字
            return None

    async def synthesize_stream(
        self, text: str, voice: str | None = None
    ) -> AsyncIterator[bytes]:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream(
                    "POST",
                    f"{self._base_url}/audio/speech",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json={
                        "model": os.getenv("TTS_MODEL", ""),
                        "input": text,
                        "voice": resolve_voice(voice),
                        "response_format": "wav",
                    },
                ) as resp:
                    resp.raise_for_status()
                    async for chunk in resp.aiter_bytes():
                        if chunk:
                            yield chunk
        except Exception:  # noqa: BLE001 - 合成失败则降级为纯文字（无音频）
            return


class PlaceholderTTS(TTSProvider):
    @property
    def is_placeholder(self) -> bool:
        return True

    def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        return None

    async def synthesize_stream(
        self, text: str, voice: str | None = None
    ) -> AsyncIterator[bytes]:
        if False:  # 使本方法成为 async generator
            yield b""
        return


_tts: TTSProvider | None = None


def reset_tts_provider() -> None:
    """清空 TTS 单例，下次按最新环境变量重建（供在线改 key 后即时生效）。"""
    global _tts
    _tts = None


def get_tts_provider() -> TTSProvider:
    global _tts
    if _tts is None:
        key = os.getenv("TTS_API_KEY", "")
        url = os.getenv("TTS_BASE_URL", "")
        _tts = CloudTTS(key, url) if (key and url) else PlaceholderTTS()
    return _tts
