"""Development-only live transcript relay (issue #85). Registered only when
`FASTAPI_ENV=development`; not part of the AOI API spec.

The browser streams 16 kHz mono 16-bit PCM over this WebSocket while the
candidate speaks; the backend relays it to the livestt service of
compose.livestt.yml and relays its JSON text frames back. Nothing is stored.
The browser ends an answer with the text "eof"; the service then sends
`{"type": "final", ...}` and closes. Errors reach the browser as
`{"type": "error", "code": ...}`.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Protocol

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from app.core.config import settings

router = APIRouter(prefix="/dev/stt", tags=["dev-stt"])

MAX_FRAME_BYTES = 64 * 1024  # 2 s of audio; the browser sends ~100 ms
MAX_SECONDS = 300.0
IDLE_SECONDS = 30.0
CONNECT_SECONDS = 5.0


class Upstream(Protocol):
    async def send(self, message: bytes | str) -> None: ...
    async def close(self) -> None: ...
    def __aiter__(self) -> AsyncIterator[str | bytes]: ...


async def _connect_livestt() -> Upstream:
    return await connect(
        settings.LIVESTT_URL, open_timeout=CONNECT_SECONDS, max_size=MAX_FRAME_BYTES
    )


# Replaced in tests.
connect_upstream: Callable[[], Awaitable[Upstream]] = _connect_livestt


class _Stop(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


async def _browser_to_upstream(websocket: WebSocket, upstream: Upstream) -> None:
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
            await upstream.send(data)
        elif message.get("text") == "eof":
            await upstream.send("eof")
            return


async def _upstream_to_browser(websocket: WebSocket, upstream: Upstream) -> None:
    async for message in upstream:
        if isinstance(message, str):
            await websocket.send_text(message)


async def _relay(websocket: WebSocket, upstream: Upstream) -> None:
    down = asyncio.create_task(_upstream_to_browser(websocket, upstream))
    up = asyncio.create_task(_browser_to_upstream(websocket, upstream))
    try:
        async with asyncio.timeout(MAX_SECONDS):
            # The answer ends when the service has sent its final text and
            # closed. The browser side ending first is either "eof" (then wait
            # for that final text) or an error.
            done, _ = await asyncio.wait(
                {down, up}, return_when=asyncio.FIRST_COMPLETED
            )
            if down in done:
                down.result()
            else:
                up.result()
                await down
    except TimeoutError:
        raise _Stop("too_long")
    except WebSocketException:
        raise _Stop("unavailable")
    finally:
        for task in (down, up):
            task.cancel()
        await asyncio.gather(down, up, return_exceptions=True)


@router.websocket("/live")
async def live(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        upstream = await connect_upstream()
    except OSError, TimeoutError, WebSocketException:
        await websocket.send_json({"type": "error", "code": "unavailable"})
        await websocket.close(code=1011)
        return
    try:
        await _relay(websocket, upstream)
    except WebSocketDisconnect, RuntimeError:
        # The browser left (RuntimeError: Starlette refuses to send then).
        return
    except _Stop as stop:
        with contextlib.suppress(Exception):
            await websocket.send_json({"type": "error", "code": stop.code})
    finally:
        with contextlib.suppress(Exception):
            await upstream.close()
    with contextlib.suppress(Exception):
        await websocket.close()
