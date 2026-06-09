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
