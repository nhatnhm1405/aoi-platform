"""Live speech to text of a voice answer over WebSocket (issue #111).

`/candidate/turns/{turn_id}/answer/live`, one connection per recording:

1. The browser sends `{"token": "<session token>"}` as the first text frame
   (never in the URL, so it stays out of logs).
2. The server checks the turn like an answer, opens live speech to text
   and sends `{"type": "ready"}`.
3. The browser streams 16 kHz mono 16-bit PCM as binary frames and sends the
   text frame `eof` when the candidate stops. Meanwhile the server sends
   `{"type": "partial", "text": ...}`: the whole answer heard so far.
4. The server sends `{"type": "final", "text": ..., "signature": ...}` and
   closes. An empty text (no speech) has no signature.

Nothing is stored here and no audio is kept. The answer is stored only when
the browser posts the final text and its signature to
`POST /candidate/turns/{turn_id}/answer/live`, so the candidate may record
again before sending. Errors arrive as `{"type": "error", "code": ...}`
before the server closes: the API error codes of the turn checks,
`STT_UNAVAILABLE`, or `BAD_MESSAGE`, `IDLE_TIMEOUT`, `FRAME_TOO_LARGE`.
"""

import asyncio
import contextlib
import json
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import AIServiceDep
from app.core.db import engine
from app.core.errors import AppError, ErrorCode
from app.repositories.interview_flow import InterviewFlowRepository
from app.services.ai.base import AIError, AIService, LiveTranscription
from app.services.interview_flow import InterviewFlowService, sign_live_transcript

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/candidate", tags=["candidate"])

TOKEN_SECONDS = 10.0
IDLE_SECONDS = 30.0
# The browser stops recording at 300 s; the server ends the audio a bit later.
MAX_AUDIO_SECONDS = 310.0
# Bound on the wait for the final text, on top of the provider's own limit.
FINAL_MARGIN_SECONDS = 15.0
MAX_FRAME_BYTES = 64 * 1024  # 2 s of audio; the browser sends ~100 ms


class _Stop(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


def check_turn(ai: AIService, token: str, turn_id: uuid.UUID) -> int:
    """Seconds the answer may stream. A session of its own: the WebSocket
    must not keep a database connection while the candidate speaks."""
    with Session(engine) as db:
        service = InterviewFlowService(InterviewFlowRepository(db), ai)
        return service.check_live_turn(token, turn_id)


async def _read_token(websocket: WebSocket) -> str:
    try:
        message = await asyncio.wait_for(websocket.receive_text(), TOKEN_SECONDS)
        token = json.loads(message).get("token")
    except TimeoutError, ValueError, KeyError, AttributeError:
        raise _Stop(ErrorCode.INVALID_TOKEN) from None
    if not isinstance(token, str) or not token:
        raise _Stop(ErrorCode.INVALID_TOKEN)
    return token


async def _browser_to_live(websocket: WebSocket, live: LiveTranscription) -> None:
    while True:
        try:
            message = await asyncio.wait_for(websocket.receive(), IDLE_SECONDS)
        except TimeoutError:
            raise _Stop("IDLE_TIMEOUT") from None
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000))
        data = message.get("bytes")
        if data is not None:
            if len(data) > MAX_FRAME_BYTES:
                raise _Stop("FRAME_TOO_LARGE")
            await live.send_audio(data)
        elif message.get("text") == "eof":
            await live.end_audio()
            return
        else:
            raise _Stop("BAD_MESSAGE")


async def _live_to_browser(websocket: WebSocket, live: LiveTranscription) -> str:
    async for item in live.texts():
        if item.final:
            return item.text
        await websocket.send_json({"type": "partial", "text": item.text})
    raise AIError("Live transcription ended without a final text")


async def _end_at(seconds: float, live: LiveTranscription) -> None:
    await asyncio.sleep(seconds)
    await live.end_audio()


async def _relay(websocket: WebSocket, live: LiveTranscription, seconds: float) -> str:
    """The final text of the answer."""
    up = asyncio.create_task(_browser_to_live(websocket, live))
    down = asyncio.create_task(_live_to_browser(websocket, live))
    limit = asyncio.create_task(_end_at(seconds, live))
    try:
        async with asyncio.timeout(seconds + FINAL_MARGIN_SECONDS):
            done, _ = await asyncio.wait({up, down}, return_when="FIRST_COMPLETED")
            if down in done:
                return down.result()
            up.result()  # The browser left or broke the protocol.
            return await down
    finally:
        for task in (up, down, limit):
            task.cancel()
        await asyncio.gather(up, down, limit, return_exceptions=True)


async def _fail(websocket: WebSocket, code: str, close_code: int) -> None:
    with contextlib.suppress(Exception):
        await websocket.send_json({"type": "error", "code": code})
        await websocket.close(code=close_code)


@router.websocket("/turns/{turn_id}/answer/live")
async def answer_live(
    websocket: WebSocket, turn_id: uuid.UUID, ai: AIServiceDep
) -> None:
    await websocket.accept()
    try:
        token = await _read_token(websocket)
        seconds = await run_in_threadpool(check_turn, ai, token, turn_id)
    except _Stop as stop:
        await _fail(websocket, stop.code, 1008)
        return
    except AppError as exc:
        await _fail(websocket, exc.code, 1008)
        return
    except WebSocketDisconnect:
        return
    try:
        live = await ai.open_live_transcription()
    except AIError:
        await _fail(websocket, ErrorCode.STT_UNAVAILABLE, 1011)
        return
    loop = asyncio.get_running_loop()
    started = loop.time()
    try:
        await websocket.send_json({"type": "ready"})
        text = await _relay(websocket, live, min(float(seconds), MAX_AUDIO_SECONDS))
    except WebSocketDisconnect, RuntimeError:
        # The browser left (RuntimeError: Starlette refuses to send then).
        return
    except _Stop as stop:
        await _fail(websocket, stop.code, 1008)
        return
    except AIError, TimeoutError:
        await _fail(websocket, ErrorCode.STT_UNAVAILABLE, 1011)
        return
    finally:
        await live.close()
    logger.info(
        "Live answer finished: %.1f s, %d characters",
        loop.time() - started,
        len(text),
    )
    final: dict[str, str] = {"type": "final", "text": text}
    if text:
        final["signature"] = sign_live_transcript(turn_id, text)
    with contextlib.suppress(Exception):
        await websocket.send_json(final)
        await websocket.close(code=1000)
