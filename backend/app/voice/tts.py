"""TTS 适配器 [S5 · Checklist #25 / R7 · D7]

- CloudTTS：云端语音合成（多音色 + 西语，OpenAI 兼容 /audio/speech；mp3 输出、情绪/语速可控）
- PlaceholderTTS：无 Key 时占位（不产音频，回复仅文字）

逐句整段合成：service.stream_tts_b64 按句调用，前端按句排队边到边播（首句即出声）。
情绪/语气经 style（instruct + speed + gain）控制，instruct 以 <|endofprompt|> 注入。
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod

import httpx

from app.voice.voices import resolve_voice


class TTSProvider(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def synthesize(
        self, text: str, voice: str | None = None, style: dict | None = None
    ) -> bytes | None:
        """文本 -> 音频字节(mp3)；占位实现返回 None（表示无音频，需降级文字）。"""


class CloudTTS(TTSProvider):
    def __init__(self, api_key: str, base_url: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client: httpx.Client | None = None

    @property
    def is_placeholder(self) -> bool:
        return False

    def _get_client(self) -> httpx.Client:
        """复用 HTTP 连接：跨句/跨轮共享，省去每句 TLS 握手开销。"""
        if self._client is None:
            self._client = httpx.Client(timeout=30.0)
        return self._client

    def synthesize(
        self, text: str, voice: str | None = None, style: dict | None = None
    ) -> bytes | None:
        style = style or {}
        instruct = str(style.get("instruct") or "").strip()
        # 情绪/语气：自然语言指令 + <|endofprompt|> 前缀（CosyVoice2 细粒度控制）
        text_in = f"{instruct}<|endofprompt|>{text}" if instruct else text
        try:
            resp = self._get_client().post(
                f"{self._base_url}/audio/speech",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": os.getenv("TTS_MODEL", ""),
                    "input": text_in,
                    "voice": resolve_voice(voice),
                    "response_format": "mp3",
                    "speed": float(style.get("speed", 1.0)),
                    "gain": float(style.get("gain", 0)),
                },
            )
            resp.raise_for_status()
            return resp.content
        except Exception:  # noqa: BLE001 - 合成失败则降级为纯文字
            return None


class PlaceholderTTS(TTSProvider):
    @property
    def is_placeholder(self) -> bool:
        return True

    def synthesize(
        self, text: str, voice: str | None = None, style: dict | None = None
    ) -> bytes | None:
        return None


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
