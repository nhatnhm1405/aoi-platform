import asyncio
import base64
import contextlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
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
        elif isinstance(message, str):
            pass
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


def test_question_is_passed_on_trimmed(
    client: TestClient, upstreams: list[FakeLiveStt]
) -> None:
    long = "x" * (dev_live_stt.MAX_QUESTION_CHARS + 10)
    with client.websocket_connect(URL) as ws:
        ws.send_text(json.dumps({"question": "Docker là gì?"}))
        ws.send_text(json.dumps({"question": long}))
        ws.send_text(json.dumps({"question": 1}))
        ws.send_text("[1, 2]")
        ws.send_text("eof")
        assert ws.receive_json()["type"] == "final"
    assert upstreams[0].sent == [
        json.dumps({"question": "Docker là gì?"}, ensure_ascii=False),
        json.dumps({"question": "x" * dev_live_stt.MAX_QUESTION_CHARS}),
        "eof",
    ]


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


# --- Gemini Live -------------------------------------------------------------


class FakeGeminiSocket:
    """Gemini Live: interim text per audio chunk, the final text at the end.

    Audio b"gbreak" breaks the connection; `setup_reply` replaces the
    setupComplete answer; with `answer_end=False` it stays quiet after the
    end of the audio.
    """

    def __init__(
        self, setup_reply: dict[str, object] | None = None, answer_end: bool = True
    ) -> None:
        self.sent: list[dict[str, Any]] = []
        self.closed = False
        self.setup_reply = setup_reply or {"setupComplete": {}}
        self.answer_end = answer_end
        self.out: asyncio.Queue[str | None] = asyncio.Queue()

    async def send(self, message: str) -> None:
        data = json.loads(message)
        self.sent.append(data)
        if "setup" in data:
            await self.out.put(json.dumps(self.setup_reply))
            return
        realtime = data["realtimeInput"]
        if "audio" in realtime:
            audio = base64.b64decode(realtime["audio"]["data"])
            if audio == b"gbreak":
                await self.out.put(None)
                return
            interim = {"interimInputTranscription": {"text": f"{len(audio)} bytes"}}
            await self.out.put(json.dumps({"serverContent": interim}))
        elif realtime.get("audioStreamEnd") and self.answer_end:
            final = {"inputTranscription": {"text": "xin chào"}}
            await self.out.put(json.dumps({"serverContent": final}))
            await self.out.put(
                json.dumps({"serverContent": {"generationComplete": True}})
            )

    async def recv(self) -> str:
        message = await self.out.get()
        if message is None:
            raise ConnectionClosedError(None, None)
        return message

    async def close(self) -> None:
        self.closed = True


@dataclass
class Gemini:
    sockets: list[FakeGeminiSocket] = field(default_factory=list)
    # Arguments of the next FakeGeminiSocket.
    options: dict[str, Any] = field(default_factory=dict)


@pytest.fixture
def gemini(monkeypatch: pytest.MonkeyPatch) -> Gemini:
    state = Gemini()

    async def open_socket() -> FakeGeminiSocket:
        state.sockets.append(FakeGeminiSocket(**state.options))
        return state.sockets[-1]

    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-secret-key"))
    monkeypatch.setattr(dev_live_stt, "open_gemini_socket", open_socket)
    monkeypatch.setattr(dev_live_stt, "GEMINI_POLL_SECONDS", 0.01)
    return state


def receive_all(ws: Any) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            messages.append(ws.receive_json())
    return messages


def gemini_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [m for m in messages if m.get("engine") == "gemini-live"]


def test_gemini_live_runs_next_to_livestt(
    client: TestClient, upstreams: list[FakeLiveStt], gemini: Gemini
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"\x00" * 320)
        ws.send_text("eof")
        messages = receive_all(ws)
    model = settings.GEMINI_LIVE_STT_MODEL
    assert gemini_messages(messages) == [
        {"type": "info", "engine": "gemini-live", "detail": model},
        {"type": "partial", "engine": "gemini-live", "text": "320 bytes"},
        {"type": "segment", "engine": "gemini-live", "text": "xin chào"},
        {"type": "final", "engine": "gemini-live", "text": ""},
    ]
    assert {"type": "final", "text": "xin chào"} in messages  # livestt
    (socket,) = gemini.sockets
    setup = socket.sent[0]["setup"]
    assert setup["model"] == f"models/{model}"
    assert setup["generationConfig"] == {"responseModalities": ["TEXT"]}
    transcription = setup["inputAudioTranscription"]
    assert transcription["languageCodes"] == ["vi-VN"]
    assert "PostgreSQL" in transcription["customVocabulary"]
    assert "test-secret-key" not in json.dumps(socket.sent)
    assert socket.sent[1:] == [
        {
            "realtimeInput": {
                "audio": {
                    "data": base64.b64encode(b"\x00" * 320).decode(),
                    "mimeType": "audio/pcm;rate=16000",
                }
            }
        },
        {"realtimeInput": {"audioStreamEnd": True}},
    ]
    assert socket.closed
    assert upstreams[0].closed


def test_gemini_refusing_the_setup_leaves_livestt_running(
    client: TestClient, upstreams: list[FakeLiveStt], gemini: Gemini
) -> None:
    gemini.options["setup_reply"] = {"error": "model not found"}
    with client.websocket_connect(URL) as ws:
        ws.send_text("eof")
        messages = receive_all(ws)
    assert gemini_messages(messages)[1:] == [
        {"type": "error", "engine": "gemini-live", "code": "unavailable"}
    ]
    assert {"type": "final", "text": "xin chào"} in messages
    assert gemini.sockets[0].closed
    assert upstreams[0].closed


def test_gemini_breaking_mid_answer_leaves_livestt_running(
    client: TestClient, upstreams: list[FakeLiveStt], gemini: Gemini
) -> None:
    with client.websocket_connect(URL) as ws:
        ws.send_bytes(b"gbreak")
        while ws.receive_json() != {
            "type": "error",
            "engine": "gemini-live",
            "code": "unavailable",
        }:
            pass
        ws.send_text("eof")
        messages = receive_all(ws)
    assert {"type": "final", "text": "xin chào"} in messages
    assert not gemini_messages(messages)
    assert gemini.sockets[0].closed
    assert upstreams[0].closed


def test_gemini_quiet_after_the_audio_still_ends(
    client: TestClient,
    upstreams: list[FakeLiveStt],
    gemini: Gemini,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gemini.options["answer_end"] = False
    monkeypatch.setattr(dev_live_stt, "GEMINI_QUIET_SECONDS", 0.05)
    with client.websocket_connect(URL) as ws:
        ws.send_text("eof")
        messages = receive_all(ws)
    assert gemini_messages(messages)[-1] == {
        "type": "final",
        "engine": "gemini-live",
        "text": "",
    }
    assert gemini.sockets[0].closed
    assert upstreams[0].closed
