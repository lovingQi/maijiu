"""流式 ASR 适配器 [S5 · Checklist #24 / R7 · D7]

- CloudASR：云端语音识别（OpenAI 兼容 /audio/transcriptions 风格，通用占位，
  上线按所选厂商[火山/讯飞/阿里]协议适配）
- PlaceholderASR：无 Key 时占位（无法识别，触发降级文字）

流式：transcribe_stream 接收分片音频异步流，产出中间/最终结果。通用实现先
聚合分片再整体识别（厂商逐帧流式 WS 为上线升级点，见 _STREAMING_UPGRADE 注释）。
"""
from __future__ import annotations

import asyncio
import os
import subprocess
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx


class ASRUnavailable(Exception):
    """ASR 不可用（应降级为文字）。"""


def _transcode_to_wav(audio: bytes) -> bytes:
    """用 ffmpeg 把任意容器（浏览器录的 webm/opus 等）转成 16k 单声道 WAV。

    SiliconFlow 等 ASR 服务端解码库不支持 webm 容器，直发会返回 500，
    故发送前统一转码为 wav。ffmpeg 缺失或转码失败抛 ASRUnavailable（上层降级为文字）。
    """
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error",
                "-i", "pipe:0", "-ar", "16000", "-ac", "1", "-f", "wav", "pipe:1",
            ],
            input=audio,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
    except FileNotFoundError as e:
        raise ASRUnavailable("ffmpeg 未安装，无法转码音频") from e
    except subprocess.TimeoutExpired as e:
        raise ASRUnavailable("音频转码超时") from e
    if proc.returncode != 0 or not proc.stdout:
        detail = proc.stderr.decode("utf-8", "ignore")[:200] if proc.stderr else "未知错误"
        raise ASRUnavailable(f"音频转码失败: {detail}")
    return proc.stdout


class ASRProvider(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str: ...

    @abstractmethod
    def transcribe_stream(
        self, audio_chunks: AsyncIterator[bytes], audio_format: str = "webm"
    ) -> AsyncIterator[dict]:
        """逐片接收音频，产出 {"type":"partial"|"final","text":...}。"""
        ...


class CloudASR(ASRProvider):
    def __init__(self, api_key: str, base_url: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    @property
    def is_placeholder(self) -> bool:
        return False

    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str:
        try:
            # 统一转码为 wav 再上传（避免 webm 等容器被服务端拒绝返回 500）
            wav = _transcode_to_wav(audio)
            resp = httpx.post(
                f"{self._base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                files={"file": ("audio.wav", wav, "audio/wav")},
                data={"model": os.getenv("ASR_MODEL", "")},
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json().get("text", "")
        except ASRUnavailable:
            raise
        except Exception as e:  # noqa: BLE001
            raise ASRUnavailable(str(e)) from e

    async def transcribe_stream(
        self, audio_chunks: AsyncIterator[bytes], audio_format: str = "webm"
    ) -> AsyncIterator[dict]:
        # _STREAMING_UPGRADE: 上线时改为连接厂商 ASR WebSocket，逐帧上送并 yield partial。
        # 通用实现：聚合分片后整体识别，产出一次 final（识别在线程池执行，避免阻塞事件循环）。
        buf = bytearray()
        async for chunk in audio_chunks:
            if chunk:
                buf.extend(chunk)
        text = await asyncio.to_thread(self.transcribe, bytes(buf), audio_format)
        yield {"type": "final", "text": text}


class PlaceholderASR(ASRProvider):
    @property
    def is_placeholder(self) -> bool:
        return True

    def transcribe(self, audio: bytes, audio_format: str = "webm") -> str:
        raise ASRUnavailable("ASR 未配置（占位模式），请降级为文字输入")

    async def transcribe_stream(
        self, audio_chunks: AsyncIterator[bytes], audio_format: str = "webm"
    ) -> AsyncIterator[dict]:
        if False:  # 使本方法成为 async generator
            yield {}
        async for _ in audio_chunks:  # 排空，避免上游阻塞
            pass
        raise ASRUnavailable("ASR 未配置（占位模式），请降级为文字输入")


_asr: ASRProvider | None = None


def reset_asr_provider() -> None:
    """清空 ASR 单例，下次按最新环境变量重建（供在线改 key 后即时生效）。"""
    global _asr
    _asr = None


def get_asr_provider() -> ASRProvider:
    global _asr
    if _asr is None:
        key = os.getenv("ASR_API_KEY", "")
        url = os.getenv("ASR_BASE_URL", "")
        _asr = CloudASR(key, url) if (key and url) else PlaceholderASR()
    return _asr
