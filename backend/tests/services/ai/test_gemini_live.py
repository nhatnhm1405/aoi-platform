"""Gemini Live adapter (issue #111) with a stand-in socket: no network, no key."""

import asyncio
import base64
import json
import logging
from typing import Any

import pytest
from websockets.exceptions import ConnectionClosedError

from app.services.ai import gemini_live
from app.services.ai.base import AIUnavailableError, LiveText
from app.services.ai.gemini import CallLimits, GeminiAIService, GeminiLimits
from app.services.ai.gemini_live import LiveSettings, open_gemini_live

KEY = "test-secret-key"
SETTINGS = LiveSettings(
    api_key=KEY, model="live-model", connect_timeout=1.0, final_timeout=2.0
)


class Socket:
    """Answers each audio chunk with an interim text; the audio end with the
    finalized sentences, then `generationComplete`."""

    def __init__(
        self,
        *,
        setup_reply: dict[str, Any] | None = None,
        finals: tuple[str, ...] = ("Xin chào,", "em dùng Docker."),
        complete: bool = True,
        fail_after_audio: bool = False,
    ) -> None:
        self.sent: list[dict[str, Any]] = []
        self.out: asyncio.Queue[str | Exception] = asyncio.Queue()
        self.setup_reply = setup_reply or {"setupComplete": {}}
        self.finals = finals
        self.complete = complete
        self.fail_after_audio = fail_after_audio
        self.closed = False

    async def send(self, message: str) -> None:
        payload = json.loads(message)
        self.sent.append(payload)
        if "setup" in payload:
            await self.out.put(json.dumps(self.setup_reply))
            return
        realtime = payload["realtimeInput"]
        if "audio" in realtime:
            if self.fail_after_audio:
                await self.out.put(ConnectionClosedError(None, None))
                return
            size = len(base64.b64decode(realtime["audio"]["data"]))
            interim = {"interimInputTranscription": {"text": f"{size} bytes"}}
            await self.out.put(json.dumps({"serverContent": interim}))
        elif realtime.get("audioStreamEnd"):
            for text in self.finals:
                final = {"inputTranscription": {"text": text}}
                await self.out.put(json.dumps({"serverContent": final}))
            if self.complete:
                done = {"generationComplete": True}
                await self.out.put(json.dumps({"serverContent": done}))

    async def recv(self) -> str:
        item = await self.out.get()
        if isinstance(item, Exception):
            raise item
        return item

    async def close(self) -> None:
        self.closed = True


def _use(monkeypatch: pytest.MonkeyPatch, socket: Socket) -> list[str]:
    urls: list[str] = []

    async def fake_open(url: str, _timeout: float) -> Socket:
        urls.append(url)
        return socket

    monkeypatch.setattr(gemini_live, "open_socket", fake_open)
    monkeypatch.setattr(gemini_live, "QUIET_SECONDS", 0.2)
    monkeypatch.setattr(gemini_live, "POLL_SECONDS", 0.05)
    return urls


async def _answer(chunks: list[bytes]) -> list[LiveText]:
    live = await open_gemini_live(SETTINGS)
    texts: list[LiveText] = []

    async def read() -> None:
        async for item in live.texts():
            texts.append(item)

    reader = asyncio.create_task(read())
    for chunk in chunks:
        await live.send_audio(chunk)
        await asyncio.sleep(0.01)
    await live.end_audio()
    await asyncio.wait_for(reader, 5)
    await live.close()
    return texts


def test_setup_audio_and_final_text(monkeypatch: pytest.MonkeyPatch) -> None:
    socket = Socket()
    urls = _use(monkeypatch, socket)
    texts = asyncio.run(_answer([b"\0" * 3200, b"\0" * 1600]))

    assert urls == [f"{gemini_live.LIVE_URL}?key={KEY}"]
    setup = socket.sent[0]["setup"]
    assert setup["model"] == "models/live-model"
    assert setup["inputAudioTranscription"]["languageCodes"] == ["vi-VN"]
    assert "Docker" in setup["inputAudioTranscription"]["customVocabulary"]
    audio = socket.sent[1]["realtimeInput"]["audio"]
    assert audio["mimeType"] == "audio/pcm;rate=16000"
    assert base64.b64decode(audio["data"]) == b"\0" * 3200
    assert socket.sent[-1] == {"realtimeInput": {"audioStreamEnd": True}}
    # The running text replaces the interim words, then appends finals.
    assert [t.text for t in texts if not t.final] == [
        "3200 bytes",
        "1600 bytes",
        "Xin chào,",
        "Xin chào, em dùng Docker.",
    ]
    assert texts[-1] == LiveText("Xin chào, em dùng Docker.", True)
    assert socket.closed


def test_final_text_after_quiet_without_generation_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _use(monkeypatch, Socket(finals=("một câu",), complete=False))
    texts = asyncio.run(_answer([b"\0" * 320]))
    assert texts[-1] == LiveText("một câu", True)


def test_unfinalized_words_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, Socket(finals=(), complete=False))
    texts = asyncio.run(_answer([b"\0" * 320]))
    assert texts[-1] == LiveText("320 bytes", True)


def test_silence_gives_empty_final_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, Socket(finals=()))
    texts = asyncio.run(_answer([]))
    assert texts == [LiveText("", True)]


def test_send_after_end_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    socket = Socket()
    _use(monkeypatch, socket)

    async def run() -> None:
        live = await open_gemini_live(SETTINGS)
        await live.end_audio()
        await live.end_audio()
        await live.send_audio(b"\0" * 320)
        await live.close()

    asyncio.run(run())
    assert [list(m) for m in socket.sent] == [["setup"], ["realtimeInput"]]


@pytest.mark.parametrize(
    "socket",
    [Socket(setup_reply={"error": "bad model"}), Socket(setup_reply={"x": 1})],
)
def test_setup_failure_is_unavailable(
    monkeypatch: pytest.MonkeyPatch, socket: Socket, caplog: pytest.LogCaptureFixture
) -> None:
    _use(monkeypatch, socket)
    with caplog.at_level(logging.WARNING), pytest.raises(AIUnavailableError):
        asyncio.run(open_gemini_live(SETTINGS))
    assert socket.closed
    assert KEY not in caplog.text


def test_connection_error_is_unavailable(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def refuse(url: str, _timeout: float) -> Socket:
        raise OSError(f"cannot reach {url}")

    monkeypatch.setattr(gemini_live, "open_socket", refuse)
    with caplog.at_level(logging.WARNING), pytest.raises(AIUnavailableError):
        asyncio.run(open_gemini_live(SETTINGS))
    assert KEY not in caplog.text


def test_failure_while_speaking_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, Socket(fail_after_audio=True))
    with pytest.raises(AIUnavailableError):
        asyncio.run(_answer([b"\0" * 320]))


def test_service_without_live_settings_is_unavailable() -> None:
    limits = CallLimits(1, 0)
    service = GeminiAIService(
        object(),  # type: ignore[arg-type]
        text_model="t",
        tts_model="s",
        tts_voice="v",
        limits=GeminiLimits(stt=limits, question=limits, tts=limits, default=limits),
    )
    with pytest.raises(AIUnavailableError):
        asyncio.run(service.open_live_transcription())
