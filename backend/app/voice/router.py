"""语音 API + WebSocket 对练链路 [S5 · Checklist #24-27]"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import logger
from app.practice.service import PracticeError
from app.voice import service
from app.voice.asr import ASRUnavailable

router = APIRouter(prefix="/voice", tags=["voice"])


@router.get("/status")
def status():
    return service.voice_status()


@router.get("/voices")
def voices():
    return {"voices": service.voice_status()["voices"]}


@router.websocket("/ws")
async def voice_ws(ws: WebSocket):
    """语音对练 WebSocket。

    客户端 -> 服务端：
      {type:"start", scene_key?, reveal?}
      {type:"text", session_id, content, voice?, reveal?}
      {type:"audio", session_id, audio(base64), format?, voice?, reveal?}
      {type:"end"}
    服务端 -> 客户端：
      {type:"session", ...} / {type:"asr", text} /
      {type:"reply", ...} / {type:"degrade", reason} / {type:"error", message}
    """
    await ws.accept()
    try:
        while True:
            data = await ws.receive_json()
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

            if mtype not in ("text", "audio"):
                await ws.send_json({"type": "error", "message": f"未知消息类型：{mtype}"})
                continue

            session_id = data.get("session_id")
            reveal = bool(data.get("reveal", False))
            voice = data.get("voice")

            # 取得本轮文字（语音先 ASR；不可用则降级）
            if mtype == "audio":
                try:
                    text = service.transcribe(data.get("audio", ""), data.get("format", "webm"))
                except ASRUnavailable as e:
                    await ws.send_json(
                        {"type": "degrade", "reason": "asr_unavailable", "message": str(e)}
                    )
                    continue
                if not text.strip():
                    await ws.send_json(
                        {"type": "degrade", "reason": "empty_transcription", "message": "未识别到语音内容，请改用文字"}
                    )
                    continue
                await ws.send_json({"type": "asr", "text": text})
            else:
                text = (data.get("content") or "").strip()
                if not text:
                    await ws.send_json({"type": "error", "message": "内容为空"})
                    continue

            # 复用陪练编排
            try:
                result = service.practice_turn(session_id, text, reveal)
            except PracticeError as e:
                await ws.send_json({"type": "error", "message": str(e)})
                continue
            except Exception as e:  # noqa: BLE001
                await ws.send_json({"type": "error", "message": f"对练失败：{e}"})
                continue

            # TTS（不可用则纯文字降级）
            audio_b64 = service.synthesize_b64(result.get("reply", ""), voice)
            await ws.send_json(
                {
                    "type": "reply",
                    **result,
                    "audio": audio_b64,
                    "degraded_tts": audio_b64 is None,
                }
            )
    except WebSocketDisconnect:
        logger.debug("语音 WS 客户端断开")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"语音 WS 异常：{e}")
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:  # noqa: BLE001
            pass
