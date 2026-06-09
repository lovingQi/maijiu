"""流式 ASR 适配器 [S5 · Checklist #24]

- CloudASR：云端语音识别（OpenAI 兼容 /audio/transcriptions 风格，通用占位，
  上线按所选厂商[火山/讯飞/阿里]协议适配）
- PlaceholderASR：无 Key 时占位（无法识别，触发降级文字）

注：真正的"流式"识别走 WebSocket 分片；一期先以整段 + 通用接口落地，
保留升级到逐帧流式的扩展点。
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod

import httpx


class ASRUnavailable(Exception):
    """ASR 不可用（应降级为文字）。"""


class ASRProvider(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str: ...


class CloudASR(ASRProvider):
    def __init__(self, api_key: str, base_url: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    @property
    def is_placeholder(self) -> bool:
        return False

    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str:
        try:
            resp = httpx.post(
                f"{self._base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                files={"file": (f"audio.{audio_format}", audio, f"audio/{audio_format}")},
                data={"model": os.getenv("ASR_MODEL", "")},
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json().get("text", "")
        except Exception as e:  # noqa: BLE001
            raise ASRUnavailable(str(e)) from e


class PlaceholderASR(ASRProvider):
    @property
    def is_placeholder(self) -> bool:
        return True

    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str:
        raise ASRUnavailable("ASR 未配置（占位模式），请降级为文字输入")


_asr: ASRProvider | None = None


def get_asr_provider() -> ASRProvider:
    global _asr
    if _asr is None:
        key = os.getenv("ASR_API_KEY", "")
        url = os.getenv("ASR_BASE_URL", "")
        _asr = CloudASR(key, url) if (key and url) else PlaceholderASR()
    return _asr
