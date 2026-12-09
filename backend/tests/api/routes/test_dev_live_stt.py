import asyncio
import json
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from websockets.exceptions import ConnectionClosedError

from app.api.routes import dev_live_stt
from app.core.config import settings

URL = f"{settings.API_V1_STR}/dev/stt/live"
BREAK = "<break>"


class FakeLiveStt:
    """Answers each audio frame with a partial and "eof" with the final text."""

    def __init__(self) -> None:
        self.sent: list[bytes | str] = []
        self.closed = False
        self.out: asyncio.Queue[str | None] = asyncio.Queue()

    async def send(self, message: bytes | str) -> None:
        self.sent.append(message)
        if message == "eof":
            await self.out.put(json.dumps({"type": "final", "text": "xin chào"}))
            await self.out.put(None)
        elif message == b"break":
            await self.out.put(BREAK)
        else:
            text = f"{len(message)} bytes"
            await self.out.put(json.dumps({"type": "partial", "text": text}))

    async def close(self) -> None:
        self.closed = True
        await self.out.put(None)

    def __aiter__(self) -> AsyncIterator[str | bytes]:
        return self._messages()

    async def _messages(self) -> AsyncIterator[str | bytes]:
        while (message := await self.out.get()) is not None:
            if message == BREAK:
                raise ConnectionClosedError(None, None)
            yield message


@pytest.fixture
def upstreams(monkeypatch: pytest.MonkeyPatch) -> list[FakeLiveStt]:
    created: list[FakeLiveStt] = []

    async def connect() -> FakeLiveStt:
        created.append(FakeLiveStt())
        return created[-1]

    monkeypatch.setattr(dev_live_stt, "connect_upstream", connect)
    return created


def test_relays_audio_and_text_until_the_final_text(
    client: TestClient, upstreams: list[FakeLiveStt]
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"\x00" * 3200)
        assert ws.receive_json() == {"type": "partial", "text": "3200 bytes"}
        ws.send_bytes(b"\x01" * 1600)
        assert ws.receive_json() == {"type": "partial", "text": "1600 bytes"}
        ws.send_text("eof")
        assert ws.receive_json() == {"type": "final", "text": "xin chào"}
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    (upstream,) = upstreams
    assert upstream.sent == [b"\x00" * 3200, b"\x01" * 1600, "eof"]
    assert upstream.closed


def test_other_text_from_the_browser_is_ignored(
    client: TestClient, upstreams: list[FakeLiveStt]
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_text("hello")
        ws.send_text("eof")
        assert ws.receive_json()["type"] == "final"
    assert upstreams[0].sent == ["eof"]


def test_service_unreachable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse() -> FakeLiveStt:
        raise ConnectionRefusedError

    monkeypatch.setattr(dev_live_stt, "connect_upstream", refuse)
    with client.websocket_connect(URL) as ws:
        assert ws.receive_json() == {"type": "error", "code": "unavailable"}
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 1011


def test_service_breaks_mid_answer(
    client: TestClient, upstreams: list[FakeLiveStt]
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"break")
        assert ws.receive_json() == {"type": "error", "code": "unavailable"}
    assert upstreams[0].closed


def test_frame_too_large(client: TestClient, upstreams: list[FakeLiveStt]) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"\x00" * (dev_live_stt.MAX_FRAME_BYTES + 1))
        assert ws.receive_json() == {"type": "error", "code": "frame_too_large"}
    assert upstreams[0].sent == []
    assert upstreams[0].closed


def test_idle_browser(
    client: TestClient, upstreams: list[FakeLiveStt], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dev_live_stt, "IDLE_SECONDS", 0.05)
    with client.websocket_connect(URL) as ws:
        assert ws.receive_json() == {"type": "error", "code": "idle"}
    assert upstreams[0].closed


def test_answer_too_long(
    client: TestClient, upstreams: list[FakeLiveStt], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dev_live_stt, "MAX_SECONDS", 0.1)
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"\x00" * 320)
        assert ws.receive_json()["type"] == "partial"
        assert ws.receive_json() == {"type": "error", "code": "too_long"}
    assert upstreams[0].closed


def test_browser_leaving_closes_the_service(
    client: TestClient, upstreams: list[FakeLiveStt]
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"\x00" * 320)
        assert ws.receive_json()["type"] == "partial"
    # Leaving the block closed the browser side; the relay closes the service.
    for _ in range(50):
        if upstreams[0].closed:
            break
        asyncio.run(asyncio.sleep(0.01))
    assert upstreams[0].closed
