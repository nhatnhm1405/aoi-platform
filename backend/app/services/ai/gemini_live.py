"""Live speech to text with the Gemini Live API (issue #111).

The backend holds the WebSocket to Google, so the API key never reaches the
browser. It talks the documented v1beta protocol directly: the installed
`google-genai` SDK does not return the interim transcriptions yet. Measured
in the #85 spike (`gemini-3.5-transcribe-live`, 18/12/2026).
"""

import asyncio
import base64
import contextlib
import json
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, WebSocketException

from app.services.ai.base import AIUnavailableError, LiveText, LiveTranscription

logger = logging.getLogger(__name__)

LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
MAX_MESSAGE_BYTES = 1024 * 1024
# After the audio ends: done once Gemini is quiet this long. It normally sends
# the last text within ~1 s (spike #85).
QUIET_SECONDS = 3.0
POLL_SECONDS = 0.5
# Biases recognition toward these terms (Live API customVocabulary).
IT_TERMS = [
    "PostgreSQL", "MySQL", "Docker", "Docker Compose", "Kubernetes", "REST API",
    "WebSocket", "React", "JavaScript", "TypeScript", "Python", "FastAPI",
    "Redis", "backend", "frontend", "database", "SQL", "JSON", "Git", "GitHub",
    "endpoint", "index", "cache", "EXPLAIN", "HTTP", "request", "response",
    "log", "API", "microservice", "CI/CD", "unit test",
]  # fmt: skip


class LiveSocket(Protocol):
    """The part of a websockets client connection used here."""

    async def send(self, message: str) -> None: ...
    async def recv(self) -> str | bytes: ...
    async def close(self) -> None: ...


@dataclass(frozen=True)
class LiveSettings:
    api_key: str
    model: str
    connect_timeout: float
    final_timeout: float


async def _open_socket(url: str, timeout: float) -> LiveSocket:
    return await connect(url, open_timeout=timeout, max_size=MAX_MESSAGE_BYTES)


# Replaced in tests.
open_socket: Callable[[str, float], Awaitable[LiveSocket]] = _open_socket


def _log_failure(exc: BaseException) -> None:
    # Never log the URL or the exception text: the URL carries the API key.
    reason = exc.rcvd.reason if isinstance(exc, ConnectionClosed) and exc.rcvd else ""
    logger.warning("Gemini Live unavailable: %s %s", type(exc).__name__, reason)


def _join(parts: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


async def open_gemini_live(config: LiveSettings) -> LiveTranscription:
    socket: LiveSocket | None = None
    try:
        socket = await open_socket(
            f"{LIVE_URL}?key={config.api_key}", config.connect_timeout
        )
        await socket.send(_setup(config.model))
        reply = await asyncio.wait_for(socket.recv(), config.connect_timeout)
        if "setupComplete" not in json.loads(reply):
            raise ValueError("no setupComplete")
    except (OSError, TimeoutError, ValueError, WebSocketException) as exc:
        _log_failure(exc)
        if socket is not None:
            with contextlib.suppress(Exception):
                await socket.close()
        raise AIUnavailableError("Gemini Live is unavailable") from None
    logger.info("Gemini Live opened model=%s", config.model)
    return GeminiLiveTranscription(socket, final_timeout=config.final_timeout)


def _setup(model: str) -> str:
    return json.dumps(
        {
            "setup": {
                "model": f"models/{model}",
                "generationConfig": {"responseModalities": ["TEXT"]},
                "inputAudioTranscription": {
                    "languageCodes": ["vi-VN"],
                    "customVocabulary": IT_TERMS,
                    "mode": "VERBATIM",
                },
            }
        }
    )


class GeminiLiveTranscription(LiveTranscription):
    """Interim transcriptions are the running text of the current sentence,
    finalized ones (`inputTranscription`) are appended to the answer."""

    def __init__(self, socket: LiveSocket, *, final_timeout: float) -> None:
        self._socket = socket
        self._final_timeout = final_timeout
        self._ended_at: float | None = None

    async def _send(self, payload: dict[str, Any]) -> None:
        with contextlib.suppress(WebSocketException):
            # A broken connection shows up on the receiving side.
            await self._socket.send(json.dumps(payload))

    async def send_audio(self, pcm: bytes) -> None:
        if not pcm or self._ended_at is not None:
            return
        audio = base64.b64encode(pcm).decode()
        await self._send(
            {
                "realtimeInput": {
                    "audio": {"data": audio, "mimeType": "audio/pcm;rate=16000"}
                }
            }
        )

    async def end_audio(self) -> None:
        if self._ended_at is not None:
            return
        self._ended_at = asyncio.get_running_loop().time()
        await self._send({"realtimeInput": {"audioStreamEnd": True}})

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self._socket.close()

    def _finished(self, now: float, last: float) -> bool:
        if self._ended_at is None:
            return False
        quiet = now - max(self._ended_at, last) >= QUIET_SECONDS
        return quiet or now - self._ended_at >= self._final_timeout

    async def texts(self) -> AsyncIterator[LiveText]:
        loop = asyncio.get_running_loop()
        segments: list[str] = []
        # Words of the current sentence not finalized yet; kept in the final
        # text if Gemini stops before finalizing them.
        interim = ""
        shown = ""
        last = loop.time()
        receive: asyncio.Future[str | bytes] | None = None
        try:
            while True:
                if receive is None:
                    receive = asyncio.ensure_future(self._socket.recv())
                done, _ = await asyncio.wait({receive}, timeout=POLL_SECONDS)
                if not done:
                    if self._finished(loop.time(), last):
                        break
                    continue
                raw, receive = receive.result(), None
                last = loop.time()
                content = json.loads(raw).get("serverContent") or {}
                if final := content.get("inputTranscription"):
                    segments.append(str(final.get("text", "")))
                    interim = ""
                elif partial := content.get("interimInputTranscription"):
                    interim = str(partial.get("text", ""))
                text = _join([*segments, interim])
                if text != shown:
                    shown = text
                    yield LiveText(text)
                if content.get("generationComplete") and self._ended_at is not None:
                    break
        except (WebSocketException, ValueError, AttributeError) as exc:
            # The server may close the stream once it has sent everything.
            if self._ended_at is None or not isinstance(exc, ConnectionClosed):
                _log_failure(exc)
                raise AIUnavailableError("Gemini Live failed") from None
        finally:
            if receive is not None:
                receive.cancel()
        yield LiveText(_join([*segments, interim]), True)
