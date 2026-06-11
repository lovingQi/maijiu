"""语音 API + WebSocket 对练链路 [S5 · Checklist #24-27 / R7 · D7]

WebSocket 协议（客户端 -> 服务端）：
  JSON {type:"start", scene_key?}
  JSON {type:"text", session_id, content, voice?, reveal?}
  JSON {type:"audio", session_id, audio(base64), format?, voice?, reveal?}   # 兼容一次性
  JSON {type:"audio_start", session_id, format?, voice?, reveal?}            # 流式开始
  二进制帧 ...                                                                # 音频分片
  JSON {type:"audio_end"}                                                    # 流式结束
  JSON {type:"end"}
服务端 -> 客户端：
  {type:"session"} / {type:"asr",text} / {type:"reply_text",...} /
  {type:"audio_chunk",audio} / {type:"reply_done",first_audio_ms,degraded_tts} /
  {type:"degrade",reason} / {type:"error",message}
"""
from __future__ import annotations

import time

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.auth.security import decode_token
from app.core.config import get_settings
from app.core.logging import logger
from app.practice.service import PracticeError
from app.voice import service
from app.voice.asr import ASRUnavailable

router = APIRouter(prefix="/voice", tags=["voice"])
settings = get_settings()


@router.get("/status")
def status():
    return service.voice_status()


@router.get("/voices")
def voices():
    return {"voices": service.voice_status()["voices"]}


async def _stream_turn(
    ws: WebSocket, session_id, text: str, voice, reveal: bool, t_release: float,
    model=None, thinking: bool = False, heuristic: bool = False,
) -> None:
    """跑一轮对练并以句级流式 TTS 返回，记录端到端首音延迟。"""
    import asyncio

    try:
        result = await asyncio.to_thread(
            service.practice_turn, session_id, text, reveal, model, thinking, heuristic
        )
    except PracticeError as e:
        await ws.send_json({"type": "error", "message": str(e)})
        return
    except Exception as e:  # noqa: BLE001
        await ws.send_json({"type": "error", "message": f"对练失败：{e}"})
        return

    reply = result.get("reply", "")
    await ws.send_json({"type": "reply_text", **result})

    actual_voice = service.voice_for_session(session_id, voice)
    style = service.build_tts_style(session_id, result.get("strategy"))
    first_audio_ms: int | None = None
    sent_any = False
    try:
        async for b64 in service.stream_tts_b64(reply, actual_voice, style):
            if first_audio_ms is None:
                first_audio_ms = int((time.perf_counter() - t_release) * 1000)
            sent_any = True
            await ws.send_json({"type": "audio_chunk", "audio": b64})
    except Exception as e:  # noqa: BLE001 - 合成异常则降级纯文字
        logger.warning(f"流式 TTS 异常，降级纯文字：{e}")

    await ws.send_json(
        {
            "type": "reply_done",
            "degraded_tts": not sent_any,
            "first_audio_ms": first_audio_ms,
            "target_ms": int(settings.voice_first_audio_target_seconds * 1000),
        }
    )
    _trace_first_audio(session_id, first_audio_ms)


def _trace_first_audio(session_id, first_audio_ms) -> None:
    if first_audio_ms is None:
        return
    try:
        from app.observability.langfuse_client import record_event

        record_event(
            name="voice.first_audio",
            metadata={
                "session_id": session_id,
                "first_audio_ms": first_audio_ms,
                "target_ms": int(settings.voice_first_audio_target_seconds * 1000),
            },
        )
    except Exception:  # noqa: BLE001
        pass


@router.websocket("/ws")
async def voice_ws(ws: WebSocket, token: str | None = Query(default=None)):
    import asyncio

    # 鉴权：WS 经查询参数 token 校验（与 REST 的 Bearer 等价）
    if not token or not decode_token(token):
        await ws.close(code=4401)
        return

    await ws.accept()
    audio_buf = bytearray()
    audio_ctx: dict | None = None
    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break

            # 二进制音频分片（流式上行）
            if msg.get("bytes") is not None:
                if audio_ctx is not None:
                    audio_buf.extend(msg["bytes"])
                continue

            raw = msg.get("text")
            if raw is None:
                continue
            import json

            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "message": "非法消息（需 JSON）"})
                continue

            mtype = data.get("type")

            if mtype == "start":
                try:
                    info = service.start_session(data.get("scene_key") or None)
                    await ws.send_json({"type": "session", **info})
                except Exception as e:  # noqa: BLE001
                    await ws.send_json({"type": "error", "message": f"开局失败：{e}"})
                continue

            if mtype == "end":
                await ws.close()
                break

            if mtype == "audio_start":
                audio_ctx = {
                    "session_id": data.get("session_id"),
                    "voice": data.get("voice"),
                    "reveal": bool(data.get("reveal", False)),
                    "format": data.get("format", "webm"),
                    "model": data.get("model"),
                    "thinking": bool(data.get("thinking", False)),
                    "heuristic": bool(data.get("heuristic", False)),
                }
                audio_buf = bytearray()
                continue

            if mtype == "audio_end":
                t_release = time.perf_counter()
                if audio_ctx is None:
                    await ws.send_json({"type": "error", "message": "未开始音频流"})
                    continue
                ctx = audio_ctx
                audio_ctx = None
                audio = bytes(audio_buf)
                audio_buf = bytearray()
                try:
                    text = await asyncio.to_thread(
                        service.transcribe_bytes, audio, ctx["format"]
                    )
                except ASRUnavailable as e:
                    await ws.send_json(
                        {"type": "degrade", "reason": "asr_unavailable", "message": str(e)}
                    )
                    continue
                if not text.strip():
                    await ws.send_json(
                        {"type": "degrade", "reason": "empty_transcription",
                         "message": "未识别到语音内容，请改用文字"}
                    )
                    continue
                await ws.send_json({"type": "asr", "text": text})
                await _stream_turn(
                    ws, ctx["session_id"], text, ctx["voice"], ctx["reveal"], t_release,
                    ctx.get("model"), bool(ctx.get("thinking", False)),
                    bool(ctx.get("heuristic", False)),
                )
                continue

            if mtype == "audio":  # 兼容：一次性 base64 音频
                t_release = time.perf_counter()
                try:
                    text = await asyncio.to_thread(
                        service.transcribe, data.get("audio", ""), data.get("format", "webm")
                    )
                except ASRUnavailable as e:
                    await ws.send_json(
                        {"type": "degrade", "reason": "asr_unavailable", "message": str(e)}
                    )
                    continue
                if not text.strip():
                    await ws.send_json(
                        {"type": "degrade", "reason": "empty_transcription",
                         "message": "未识别到语音内容，请改用文字"}
                    )
                    continue
                await ws.send_json({"type": "asr", "text": text})
                await _stream_turn(
                    ws, data.get("session_id"), text, data.get("voice"),
                    bool(data.get("reveal", False)), t_release, data.get("model"),
                    bool(data.get("thinking", False)),
                    bool(data.get("heuristic", False)),
                )
                continue

            if mtype == "text":
                t_release = time.perf_counter()
                text = (data.get("content") or "").strip()
                if not text:
                    await ws.send_json({"type": "error", "message": "内容为空"})
                    continue
                await _stream_turn(
                    ws, data.get("session_id"), text, data.get("voice"),
                    bool(data.get("reveal", False)), t_release, data.get("model"),
                    bool(data.get("thinking", False)),
                    bool(data.get("heuristic", False)),
                )
                continue

            await ws.send_json({"type": "error", "message": f"未知消息类型：{mtype}"})
    except WebSocketDisconnect:
        logger.debug("语音 WS 客户端断开")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"语音 WS 异常：{e}")
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:  # noqa: BLE001
            pass
