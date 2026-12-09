"""Live transcript service for compose.livestt.yml (issue #85).

Runs inside the livestt container, not in the backend. One WebSocket per
answer: the client sends 16 kHz mono 16-bit PCM in binary frames and the text
"eof" at the end. Every engine in LIVESTT_ENGINES hears the same audio and
answers with JSON text frames carrying its name in "engine":

- {"type": "info", "engine": ..., "detail": ...}  once, at the start
- {"type": "partial", "engine": ..., "text": ...} the sentence being spoken
- {"type": "segment", "engine": ..., "text": ...} a sentence that is closed
- {"type": "final", "engine": ..., "text": ...}   the last words after "eof"

The service closes once every engine has sent "final". Everything runs on the
CPU and nothing is stored.

- vosk: Kaldi, streams natively.
- sherpa: sherpa-onnx Zipformer, which only decodes whole utterances. Silero
  VAD cuts the speech at pauses; while an utterance goes on it is decoded again
  every PARTIAL_SECONDS (partial), and once more when the pause comes (segment).
  With LIVESTT_HOTWORDS=1 it boosts the IT terms of /hotwords.txt.
"""

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from http import HTTPStatus
from typing import Protocol

import numpy as np
import sherpa_onnx
from vosk import KaldiRecognizer, Model, SetLogLevel
from websockets.asyncio.server import ServerConnection, serve
from websockets.http11 import Request, Response

SAMPLE_RATE = 16000
MAX_FRAME_BYTES = 64 * 1024
PORT = 2700
VAD_WINDOW = 512
PARTIAL_SECONDS = 0.6

ENGINES = [e for e in os.environ.get("LIVESTT_ENGINES", "vosk,sherpa").split(",") if e]
SHERPA_DIR = "/models/sherpa-onnx-zipformer-vi-int8-2025-04-20"
HOTWORDS = os.environ.get("LIVESTT_HOTWORDS", "1") == "1"

Send = Callable[[str, str], Awaitable[None]]


class Engine(Protocol):
    async def start(self) -> None: ...
    async def accept(self, pcm: bytes) -> None: ...
    async def finish(self) -> None: ...


# --- vosk -------------------------------------------------------------------

SetLogLevel(-1)
vosk_model = (
    Model(os.path.join("/models", os.environ["LIVESTT_MODEL"]))
    if "vosk" in ENGINES
    else None
)


def _text(result: str, key: str) -> str:
    return str(json.loads(result).get(key, ""))


class Vosk:
    def __init__(self, send: Send) -> None:
        assert vosk_model is not None
        self.send = send
        self.recognizer = KaldiRecognizer(vosk_model, SAMPLE_RATE)
        self.last_partial = ""

    async def start(self) -> None:
        await self.send("info", os.environ["LIVESTT_MODEL"])

    async def accept(self, pcm: bytes) -> None:
        closed = await asyncio.to_thread(self.recognizer.AcceptWaveform, pcm)
        if closed:
            text = _text(self.recognizer.Result(), "text")
            self.last_partial = ""
            if text:
                await self.send("segment", text)
            return
        partial = _text(self.recognizer.PartialResult(), "partial")
        if partial != self.last_partial:
            self.last_partial = partial
            await self.send("partial", partial)

    async def finish(self) -> None:
        final = await asyncio.to_thread(self.recognizer.FinalResult)
        await self.send("final", _text(final, "text"))


# --- sherpa-onnx ------------------------------------------------------------


def _sherpa_recognizer() -> sherpa_onnx.OfflineRecognizer:
    options: dict[str, object] = {}
    if HOTWORDS:
        options = {
            "decoding_method": "modified_beam_search",
            "hotwords_file": "/hotwords.txt",
            "hotwords_score": 2.0,
            "modeling_unit": "bpe",
            "bpe_vocab": f"{SHERPA_DIR}/bpe.vocab",
        }
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{SHERPA_DIR}/encoder-epoch-12-avg-8.int8.onnx",
        decoder=f"{SHERPA_DIR}/decoder-epoch-12-avg-8.onnx",
        joiner=f"{SHERPA_DIR}/joiner-epoch-12-avg-8.int8.onnx",
        tokens=f"{SHERPA_DIR}/tokens.txt",
        num_threads=2,
        **options,
    )


sherpa_recognizer = _sherpa_recognizer() if "sherpa" in ENGINES else None


def _vad_config() -> sherpa_onnx.VadModelConfig:
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = "/models/silero_vad.onnx"
    config.silero_vad.window_size = VAD_WINDOW
    config.silero_vad.min_silence_duration = 0.4
    config.silero_vad.max_speech_duration = 15
    config.sample_rate = SAMPLE_RATE
    return config


def _decode(samples: np.ndarray) -> str:
    assert sherpa_recognizer is not None
    stream = sherpa_recognizer.create_stream()
    stream.accept_waveform(SAMPLE_RATE, samples)
    sherpa_recognizer.decode_stream(stream)
    # The model writes upper case; lower case reads like the other engines.
    return str(stream.result.text).strip().lower()


class Sherpa:
    def __init__(self, send: Send) -> None:
        self.send = send
        self.vad = sherpa_onnx.VoiceActivityDetector(_vad_config(), 60)
        self.pending = np.zeros(0, dtype=np.float32)
        self.since_partial = 0

    async def start(self) -> None:
        await self.send("info", "hotwords on" if HOTWORDS else "hotwords off")

    async def _closed_segments(self) -> list[str]:
        texts = []
        while not self.vad.empty():
            samples = np.array(self.vad.front.samples, dtype=np.float32)
            self.vad.pop()
            text = await asyncio.to_thread(_decode, samples)
            if text:
                texts.append(text)
        return texts

    async def accept(self, pcm: bytes) -> None:
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        self.pending = np.concatenate([self.pending, samples])
        usable = len(self.pending) - len(self.pending) % VAD_WINDOW
        for i in range(0, usable, VAD_WINDOW):
            self.vad.accept_waveform(self.pending[i : i + VAD_WINDOW])
        self.pending = self.pending[usable:]
        self.since_partial += len(samples)

        for text in await self._closed_segments():
            await self.send("segment", text)
            self.since_partial = 0
        if (
            self.vad.is_speech_detected()
            and self.since_partial >= PARTIAL_SECONDS * SAMPLE_RATE
        ):
            self.since_partial = 0
            current = np.array(self.vad.current_segment.samples, dtype=np.float32)
            if len(current):
                await self.send("partial", await asyncio.to_thread(_decode, current))

    async def finish(self) -> None:
        if len(self.pending):
            self.vad.accept_waveform(self.pending)
        self.vad.flush()
        await self.send("final", " ".join(await self._closed_segments()))


# --- server -----------------------------------------------------------------

ENGINE_TYPES: dict[str, type[Vosk] | type[Sherpa]] = {"vosk": Vosk, "sherpa": Sherpa}


async def transcribe(ws: ServerConnection) -> None:
    def sender(engine: str) -> Send:
        async def send(kind: str, text: str) -> None:
            message = {"type": kind, "engine": engine}
            message["detail" if kind == "info" else "text"] = text
            await ws.send(json.dumps(message, ensure_ascii=False))

        return send

    engines: list[Engine] = [ENGINE_TYPES[name](sender(name)) for name in ENGINES]
    for engine in engines:
        await engine.start()
    async for message in ws:
        if isinstance(message, str):
            if message == "eof":
                break
            continue
        for engine in engines:
            await engine.accept(message)
    for engine in engines:
        await engine.finish()


def health(connection: ServerConnection, request: Request) -> Response | None:
    if request.path == "/health":
        return connection.respond(HTTPStatus.OK, "ok\n")
    return None


async def main() -> None:
    async with serve(
        transcribe,
        "0.0.0.0",
        PORT,
        max_size=MAX_FRAME_BYTES,
        process_request=health,
    ) as server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
