"""Development-only live transcript relay (issue #85). Registered only when
`FASTAPI_ENV=development`; not part of the AOI API spec.

The browser streams 16 kHz mono 16-bit PCM over this WebSocket while the
candidate speaks. The backend sends the same audio to every upstream and
relays their JSON text frames back; nothing is stored:

- the livestt service of compose.livestt.yml (engines on the CPU);
- with `AI_PROVIDER=gemini`, the Gemini Live API transcription model
  (`GEMINI_LIVE_STT_MODEL`), as the engine "gemini-live". The audio leaves
  the machine, and the API key stays here.

Before the audio the browser may send `{"question": ...}`; it is passed on
(trimmed) as context for the whisper engine, other text is dropped.
The browser ends an answer with the text "eof"; each engine then sends
`{"type": "final", ...}`. Errors reach the browser as
`{"type": "error", "code": ...}`, with "engine" when only that engine failed.
"""

import asyncio
import base64
import contextlib
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Protocol

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, WebSocketException

from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dev/stt", tags=["dev-stt"])

MAX_FRAME_BYTES = 64 * 1024  # 2 s of audio; the browser sends ~100 ms
MAX_SECONDS = 300.0
IDLE_SECONDS = 30.0
CONNECT_SECONDS = 5.0
MAX_QUESTION_CHARS = 500

GEMINI_LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
GEMINI_ENGINE = "gemini-live"
# After "eof": done once Gemini is quiet this long, and at the latest after
# GEMINI_FINAL_SECONDS. It normally answers with the last text in ~1 s.
GEMINI_QUIET_SECONDS = 3.0
GEMINI_FINAL_SECONDS = 10.0
GEMINI_POLL_SECONDS = 0.5
# Biases recognition toward these terms (Live API customVocabulary).
IT_TERMS = [
    "PostgreSQL", "MySQL", "Docker", "Docker Compose", "Kubernetes", "REST API",
    "WebSocket", "React", "JavaScript", "TypeScript", "Python", "FastAPI",
    "Redis", "backend", "frontend", "database", "SQL", "JSON", "Git", "GitHub",
    "endpoint", "index", "cache", "EXPLAIN", "HTTP", "request", "response",
    "log", "live transcript",
]  # fmt: skip


class Upstream(Protocol):
    async def send(self, message: bytes | str) -> None: ...
    async def close(self) -> None: ...
    def __aiter__(self) -> AsyncIterator[str | bytes]: ...


class LiveSocket(Protocol):
    """The part of a websockets client connection GeminiLive uses."""

    async def send(self, message: str) -> None: ...
    async def recv(self) -> str | bytes: ...
    async def close(self) -> None: ...


def _engine_message(kind: str, **fields: str) -> str:
    return json.dumps(
        {"type": kind, "engine": GEMINI_ENGINE, **fields}, ensure_ascii=False
    )


class GeminiLive:
    """The relay's protocol on one side, the Gemini Live API on the other.

    Interim transcriptions (the running text of the current turn) become
    "partial", finalized ones "segment". Its failures never end the answer
    for the other engines: they reach the browser as an error of this engine.
    """

    def __init__(self, socket: LiveSocket | None) -> None:
        self.socket = socket
        self.eof_at: float | None = None

    async def send(self, message: bytes | str) -> None:
        if self.socket is None:
            return
        if isinstance(message, bytes):
            audio = base64.b64encode(message).decode()
            payload: dict[str, object] = {
                "realtimeInput": {
                    "audio": {"data": audio, "mimeType": "audio/pcm;rate=16000"}
                }
            }
        elif message == "eof":
            self.eof_at = asyncio.get_running_loop().time()
            payload = {"realtimeInput": {"audioStreamEnd": True}}
        else:
            return
        with contextlib.suppress(WebSocketException):
            # A broken connection shows up on the receiving side.
            await self.socket.send(json.dumps(payload))

    async def close(self) -> None:
        if self.socket is not None:
            await self.socket.close()

    def __aiter__(self) -> AsyncIterator[str]:
        return self._messages()

    def _finished(self, now: float, last: float) -> bool:
        if self.eof_at is None:
            return False
        quiet = now - max(self.eof_at, last) >= GEMINI_QUIET_SECONDS
        return quiet or now - self.eof_at >= GEMINI_FINAL_SECONDS

    async def _messages(self) -> AsyncIterator[str]:
        yield _engine_message("info", detail=settings.GEMINI_LIVE_STT_MODEL)
        if self.socket is None:
            yield _engine_message("error", code="unavailable")
            return
        loop = asyncio.get_running_loop()
        last = loop.time()
        receive: asyncio.Future[str | bytes] | None = None
        try:
            while True:
                if receive is None:
                    receive = asyncio.ensure_future(self.socket.recv())
                done, _ = await asyncio.wait({receive}, timeout=GEMINI_POLL_SECONDS)
                if not done:
                    if self._finished(loop.time(), last):
                        break
                    continue
                raw, receive = receive.result(), None
                last = loop.time()
                content = json.loads(raw).get("serverContent") or {}
                if interim := content.get("interimInputTranscription"):
                    yield _engine_message("partial", text=interim.get("text", ""))
                if final := content.get("inputTranscription"):
                    yield _engine_message("segment", text=final.get("text", ""))
                if content.get("generationComplete") and self.eof_at is not None:
                    break
        except (WebSocketException, ValueError) as exc:
            if self.eof_at is None or isinstance(exc, ValueError):
                _log_failure(exc)
                yield _engine_message("error", code="unavailable")
                return
        finally:
            if receive is not None:
                receive.cancel()
        yield _engine_message("final", text="")


def _log_failure(exc: Exception) -> None:
    # Never log the URL: it carries the API key.
    reason = exc.rcvd.reason if isinstance(exc, ConnectionClosed) and exc.rcvd else ""
    logger.warning("Gemini Live unavailable: %s %s", type(exc).__name__, reason)


def _gemini_setup() -> str:
    return json.dumps(
        {
            "setup": {
                "model": f"models/{settings.GEMINI_LIVE_STT_MODEL}",
                "generationConfig": {"responseModalities": ["TEXT"]},
                "inputAudioTranscription": {
                    "languageCodes": ["vi-VN"],
                    "customVocabulary": IT_TERMS,
                    "mode": "VERBATIM",
                },
            }
        }
    )


async def _connect_livestt() -> Upstream:
    return await connect(
        settings.LIVESTT_URL, open_timeout=CONNECT_SECONDS, max_size=MAX_FRAME_BYTES
    )


async def _open_gemini_socket() -> LiveSocket:
    assert settings.GEMINI_API_KEY is not None
    key = settings.GEMINI_API_KEY.get_secret_value()
    return await connect(
        f"{GEMINI_LIVE_URL}?key={key}",
        open_timeout=CONNECT_SECONDS,
        max_size=1024 * 1024,
    )


async def _connect_gemini_live() -> Upstream | None:
    """None when Gemini is off; an engine that reports the error on failure."""
    if settings.AI_PROVIDER != "gemini" or settings.GEMINI_API_KEY is None:
        return None
    socket: LiveSocket | None = None
    try:
        socket = await open_gemini_socket()
        await socket.send(_gemini_setup())
        reply = await asyncio.wait_for(socket.recv(), CONNECT_SECONDS)
        if "setupComplete" not in json.loads(reply):
            raise ValueError("no setupComplete")
    except (OSError, TimeoutError, ValueError, WebSocketException) as exc:
        _log_failure(exc)
        if socket is not None:
            with contextlib.suppress(Exception):
                await socket.close()
        return GeminiLive(None)
    return GeminiLive(socket)


# Replaced in tests.
connect_upstream: Callable[[], Awaitable[Upstream]] = _connect_livestt
open_gemini_socket: Callable[[], Awaitable[LiveSocket]] = _open_gemini_socket


def _question(text: str) -> str | None:
    """The browser's `{"question": ...}` re-encoded for the service, or None."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("question"), str):
        return None
    question = data["question"][:MAX_QUESTION_CHARS]
    return json.dumps({"question": question}, ensure_ascii=False)


class _Stop(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


async def _browser_to_upstreams(
    websocket: WebSocket, upstreams: list[Upstream]
) -> None:
    async def send(message: bytes | str) -> None:
        for upstream in upstreams:
            await upstream.send(message)

    while True:
        try:
            message = await asyncio.wait_for(websocket.receive(), IDLE_SECONDS)
        except TimeoutError:
            raise _Stop("idle")
        if message["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(message.get("code", 1000))
        data = message.get("bytes")
        if data is not None:
            if len(data) > MAX_FRAME_BYTES:
                raise _Stop("frame_too_large")
            await send(data)
        elif (text := message.get("text")) == "eof":
            await send("eof")
            return
        elif text is not None and (question := _question(text)) is not None:
            await send(question)


async def _upstream_to_browser(websocket: WebSocket, upstream: Upstream) -> None:
    async for message in upstream:
        if isinstance(message, str):
            await websocket.send_text(message)


async def _relay(websocket: WebSocket, upstreams: list[Upstream]) -> None:
    up = asyncio.create_task(_browser_to_upstreams(websocket, upstreams))
    downs = {
        asyncio.create_task(_upstream_to_browser(websocket, upstream))
        for upstream in upstreams
    }
    try:
        async with asyncio.timeout(MAX_SECONDS):
            # The answer ends when every upstream has sent its final text and
            # stopped. The browser side ending first is either "eof" (then
            # wait for those final texts) or an error.
            pending: set[asyncio.Task[None]] = {up, *downs}
            while pending - {up}:
                done, pending = await asyncio.wait(
                    pending, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    task.result()
    except TimeoutError:
        raise _Stop("too_long")
    except WebSocketException:
        raise _Stop("unavailable")
    finally:
        for task in (up, *downs):
            task.cancel()
        await asyncio.gather(up, *downs, return_exceptions=True)


@router.websocket("/live")
async def live(websocket: WebSocket) -> None:
    await websocket.accept()
    livestt, gemini = await asyncio.gather(
        connect_upstream(), _connect_gemini_live(), return_exceptions=True
    )
    if isinstance(gemini, BaseException):
        raise gemini
    if isinstance(livestt, BaseException):
        if gemini is not None:
            with contextlib.suppress(Exception):
                await gemini.close()
        if not isinstance(livestt, OSError | TimeoutError | WebSocketException):
            raise livestt
        await websocket.send_json({"type": "error", "code": "unavailable"})
        await websocket.close(code=1011)
        return
    upstreams = [livestt] if gemini is None else [gemini, livestt]
    try:
        await _relay(websocket, upstreams)
    except WebSocketDisconnect, RuntimeError:
        # The browser left (RuntimeError: Starlette refuses to send then).
        return
    except _Stop as stop:
        with contextlib.suppress(Exception):
            await websocket.send_json({"type": "error", "code": stop.code})
    finally:
        for upstream in upstreams:
            with contextlib.suppress(Exception):
                await upstream.close()
    with contextlib.suppress(Exception):
        await websocket.close()
