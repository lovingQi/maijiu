import pytest

from app.voice import service
from app.voice.asr import ASRUnavailable, PlaceholderASR
from app.voice.tts import PlaceholderTTS
from app.voice.voices import VOICES, is_valid_voice


def test_voices_include_spanish():
    langs = {v["lang"] for v in VOICES}
    assert "es-ES" in langs  # 含西班牙口音音色
    assert len(VOICES) >= 3


def test_is_valid_voice():
    assert is_valid_voice(VOICES[0]["id"]) is True
    assert is_valid_voice("not-exist") is False


def test_placeholder_asr_raises():
    with pytest.raises(ASRUnavailable):
        PlaceholderASR().transcribe(b"xxx", "webm")


def test_placeholder_tts_returns_none():
    assert PlaceholderTTS().synthesize("你好", "zh-female-warm") is None


def test_voice_status_placeholder():
    st = service.voice_status()
    assert st["asr_ready"] is False
    assert st["tts_ready"] is False
    assert len(st["voices"]) >= 3


def test_synthesize_b64_placeholder_none():
    assert service.synthesize_b64("你好", None) is None


def test_transcribe_placeholder_degrades():
    import base64

    with pytest.raises(ASRUnavailable):
        service.transcribe(base64.b64encode(b"audio").decode(), "webm")


# ---------- R7 · D7 流式 ----------


def test_split_sentences():
    s = service.split_sentences("你好。今天天气不错！要不要试试？这款酒")
    assert s == ["你好。", "今天天气不错！", "要不要试试？", "这款酒"]
    assert service.split_sentences("   ") == []


def test_stream_tts_placeholder_yields_nothing():
    import asyncio

    async def _collect():
        return [c async for c in service.stream_tts_b64("你好。再见。", None)]

    assert asyncio.run(_collect()) == []  # 占位 TTS 不产出音频块（降级文字）


def test_placeholder_asr_stream_raises():
    import asyncio

    async def _run():
        async def _chunks():
            yield b"a"

        gen = PlaceholderASR().transcribe_stream(_chunks(), "webm")
        return [x async for x in gen]

    with pytest.raises(ASRUnavailable):
        asyncio.run(_run())
