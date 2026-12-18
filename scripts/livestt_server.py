"""Live transcript service for compose.livestt.yml (issue #85).

Runs inside the livestt container, not in the backend. One WebSocket per
answer: the client sends 16 kHz mono 16-bit PCM in binary frames and the text
"eof" at the end. Every engine in LIVESTT_ENGINES hears the same audio and
answers with JSON text frames carrying its name in "engine":

- {"type": "info", "engine": ..., "detail": ...}  once, at the start
- {"type": "partial", "engine": ..., "text": ...} the sentence being spoken
- {"type": "segment", "engine": ..., "text": ...} a sentence that is closed
- {"type": "final", "engine": ..., "text": ...}   the last words after "eof"

Before the audio the client may send {"question": ...} as text; whisper uses
it as context.

The service closes once every engine has sent "final". Everything runs on the
CPU and nothing is stored.

- vosk: Kaldi, streams natively.
- sherpa: sherpa-onnx Zipformer, which only decodes whole utterances. Silero
  VAD cuts the speech at pauses; while an utterance goes on it is decoded again
  every PARTIAL_SECONDS (partial), and once more when the pause comes (segment).
  With LIVESTT_HOTWORDS=1 it boosts the IT terms of /hotwords.txt.
- whisper: faster-whisper (LIVESTT_WHISPER_MODEL, CTranslate2, int8). Silero
  VAD cuts the speech the same way, but only closed utterances are decoded
  (segment, no partial), in the background so the other engines keep up. With
  LIVESTT_WHISPER_PROMPT=1 the question and a list of IT terms go in as
  initial_prompt.
"""

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from http import HTTPStatus
from typing import Protocol

import numpy as np
import sherpa_onnx
from faster_whisper import WhisperModel
from vosk import KaldiRecognizer, Model, SetLogLevel
from websockets.asyncio.server import ServerConnection, serve
from websockets.http11 import Request, Response

SAMPLE_RATE = 16000
MAX_FRAME_BYTES = 64 * 1024
PORT = 2700
VAD_WINDOW = 512
PARTIAL_SECONDS = 0.6

ENGINES = [
    e for e in os.environ.get("LIVESTT_ENGINES", "sherpa").split(",") if e
]
SHERPA_DIR = "/models/sherpa-onnx-zipformer-vi-int8-2025-04-20"
HOTWORDS = os.environ.get("LIVESTT_HOTWORDS", "1") == "1"
WHISPER_MODEL = os.environ.get("LIVESTT_WHISPER_MODEL", "phowhisper-small-ct2")
WHISPER_PROMPT = os.environ.get("LIVESTT_WHISPER_PROMPT", "1") == "1"
WHISPER_THREADS = int(os.environ.get("LIVESTT_WHISPER_THREADS", "4"))
WHISPER_BEAM = int(os.environ.get("LIVESTT_WHISPER_BEAM", "5"))
WHISPER_TERMS = (
    "PostgreSQL, MySQL, Docker, Docker Compose, Kubernetes, REST API, WebSocket, "
    "React, JavaScript, TypeScript, Python, FastAPI, Redis, backend, frontend, "
    "database, SQL, JSON, Git, GitHub, endpoint, index, cache, EXPLAIN, HTTP, "
    "request, response, log."
)
MAX_QUESTION_CHARS = 500

Send = Callable[[str, str], Awaitable[None]]


@dataclass
class Answer:
    question: str = ""


class Engine(Protocol):
    async def start(self) -> None: ...
    async def accept(self, pcm: bytes) -> None: ...
    async def finish(self) -> None: ...
    def close(self) -> None: ...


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
    def __init__(self, send: Send, answer: Answer) -> None:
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

    def close(self) -> None:
        pass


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


class Cutter:
    """Silero VAD over the incoming PCM; closed utterances come out of closed()."""

    def __init__(self) -> None:
        self.vad = sherpa_onnx.VoiceActivityDetector(_vad_config(), 60)
        self.pending = np.zeros(0, dtype=np.float32)

    def feed(self, pcm: bytes) -> int:
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        self.pending = np.concatenate([self.pending, samples])
        usable = len(self.pending) - len(self.pending) % VAD_WINDOW
        for i in range(0, usable, VAD_WINDOW):
            self.vad.accept_waveform(self.pending[i : i + VAD_WINDOW])
        self.pending = self.pending[usable:]
        return len(samples)

    def flush(self) -> None:
        if len(self.pending):
            self.vad.accept_waveform(self.pending)
        self.vad.flush()

    def closed(self) -> list[np.ndarray]:
        utterances = []
        while not self.vad.empty():
            utterances.append(np.array(self.vad.front.samples, dtype=np.float32))
            self.vad.pop()
        return utterances


def _decode(samples: np.ndarray) -> str:
    assert sherpa_recognizer is not None
    stream = sherpa_recognizer.create_stream()
    stream.accept_waveform(SAMPLE_RATE, samples)
    sherpa_recognizer.decode_stream(stream)
    # The model writes upper case; lower case reads like the other engines.
    return str(stream.result.text).strip().lower()


class Sherpa:
    def __init__(self, send: Send, answer: Answer) -> None:
        self.send = send
        self.cutter = Cutter()
        self.since_partial = 0

    async def start(self) -> None:
        await self.send("info", "hotwords on" if HOTWORDS else "hotwords off")

    async def _closed_segments(self) -> list[str]:
        texts = []
        for samples in self.cutter.closed():
            text = await asyncio.to_thread(_decode, samples)
            if text:
                texts.append(text)
        return texts

    async def accept(self, pcm: bytes) -> None:
        self.since_partial += self.cutter.feed(pcm)
        for text in await self._closed_segments():
            await self.send("segment", text)
            self.since_partial = 0
        vad = self.cutter.vad
        if (
            vad.is_speech_detected()
            and self.since_partial >= PARTIAL_SECONDS * SAMPLE_RATE
        ):
            self.since_partial = 0
            current = np.array(vad.current_segment.samples, dtype=np.float32)
            if len(current):
                await self.send("partial", await asyncio.to_thread(_decode, current))

    async def finish(self) -> None:
        self.cutter.flush()
        await self.send("final", " ".join(await self._closed_segments()))

    def close(self) -> None:
        pass


# --- faster-whisper ---------------------------------------------------------

whisper_model = (
    WhisperModel(
        f"/models/{WHISPER_MODEL}",
        device="cpu",
        compute_type="int8",
        cpu_threads=WHISPER_THREADS,
    )
    if "whisper" in ENGINES
    else None
)


def _whisper_decode(samples: np.ndarray, prompt: str) -> str:
    assert whisper_model is not None
    segments, _ = whisper_model.transcribe(
        samples,
        language="vi",
        initial_prompt=prompt or None,
        beam_size=WHISPER_BEAM,
        # Feeding earlier text back in makes Whisper repeat itself.
        condition_on_previous_text=False,
        without_timestamps=True,
        vad_filter=False,
    )
    return " ".join(segment.text.strip() for segment in segments).strip()


class Whisper:
    def __init__(self, send: Send, answer: Answer) -> None:
        self.send = send
        self.answer = answer
        self.cutter = Cutter()
        self.queue: asyncio.Queue[np.ndarray | None] = asyncio.Queue()
        self.worker: asyncio.Task[None] | None = None

    def _prompt(self) -> str:
        if not WHISPER_PROMPT:
            return ""
        return f"{self.answer.question} {WHISPER_TERMS}".strip()

    async def _work(self) -> None:
        while (samples := await self.queue.get()) is not None:
            text = await asyncio.to_thread(_whisper_decode, samples, self._prompt())
            if text:
                await self.send("segment", text)

    async def start(self) -> None:
        self.worker = asyncio.create_task(self._work())
        prompt = "prompt on" if WHISPER_PROMPT else "prompt off"
        detail = (
            f"{WHISPER_MODEL}, {prompt}, beam {WHISPER_BEAM}, {WHISPER_THREADS} threads"
        )
        await self.send("info", detail)

    async def accept(self, pcm: bytes) -> None:
        self.cutter.feed(pcm)
        for samples in self.cutter.closed():
            self.queue.put_nowait(samples)

    async def finish(self) -> None:
        self.cutter.flush()
        for samples in self.cutter.closed():
            self.queue.put_nowait(samples)
        self.queue.put_nowait(None)
        assert self.worker is not None
        await self.worker
        await self.send("final", "")

    def close(self) -> None:
        if self.worker is not None:
            self.worker.cancel()


# --- server -----------------------------------------------------------------

ENGINE_TYPES: dict[str, type[Vosk] | type[Sherpa] | type[Whisper]] = {
    "vosk": Vosk,
    "sherpa": Sherpa,
    "whisper": Whisper,
}


def _question(message: str) -> str | None:
    try:
        data = json.loads(message)
    except ValueError:
        return None
    if isinstance(data, dict) and isinstance(data.get("question"), str):
        return data["question"][:MAX_QUESTION_CHARS]
    return None


async def transcribe(ws: ServerConnection) -> None:
    def sender(engine: str) -> Send:
        async def send(kind: str, text: str) -> None:
            message = {"type": kind, "engine": engine}
            message["detail" if kind == "info" else "text"] = text
            await ws.send(json.dumps(message, ensure_ascii=False))

        return send

    answer = Answer()
    engines: list[Engine] = [
        ENGINE_TYPES[name](sender(name), answer) for name in ENGINES
    ]
    try:
        for engine in engines:
            await engine.start()
        async for message in ws:
            if isinstance(message, str):
                if message == "eof":
                    break
                question = _question(message)
                if question is not None:
                    answer.question = question
                continue
            for engine in engines:
                await engine.accept(message)
        for engine in engines:
            await engine.finish()
    finally:
        for engine in engines:
            engine.close()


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
