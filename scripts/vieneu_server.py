"""Small speech service for compose.vieneu.yml (issue #53, development only).

Runs inside the VieNeu container, not in the backend. Same request as the
project's own server (`POST /v1/audio/speech`), but it generates the whole
question at once: on a GPU that takes 0.3-1.4 s, against 1.1-3.6 s when the
audio is streamed in real-time frames. Requests that arrive together share
one batch.
"""

import queue
import threading
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from vieneu import Vieneu

SAMPLE_RATE = 48000
MAX_BATCH = 8
MAX_WAITING = 32
GATHER_SECONDS = 0.02
REQUEST_TIMEOUT_SECONDS = 30


class SpeechRequest(BaseModel):
    input: str = Field(min_length=1, max_length=1000)
    voice: str
    response_format: str = "pcm"
    sample_rate: int = SAMPLE_RATE


@dataclass
class Job:
    text: str
    voice: str
    result: Future[bytes] = field(default_factory=Future)


tts = Vieneu(mode="v3turbo")
jobs: queue.Queue[Job] = queue.Queue(MAX_WAITING)
app = FastAPI()


def to_pcm(audio: np.ndarray) -> bytes:
    return (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()


def gather(first: Job) -> list[Job]:
    batch = [first]
    while len(batch) < MAX_BATCH:
        try:
            batch.append(jobs.get(timeout=GATHER_SECONDS))
        except queue.Empty:
            break
    return batch


def work() -> None:
    while True:
        # A cancelled job (its client gave up) is not generated.
        batch = [
            j for j in gather(jobs.get()) if j.result.set_running_or_notify_cancel()
        ]
        for voice in {j.voice for j in batch}:
            group = [j for j in batch if j.voice == voice]
            try:
                audios = tts.infer_batch([j.text for j in group], voice=voice)
                for job, audio in zip(group, audios, strict=True):
                    job.result.set_result(to_pcm(np.asarray(audio)))
            except Exception as exc:  # noqa: BLE001 (the worker must survive)
                for job in group:
                    if not job.result.done():
                        job.result.set_exception(exc)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/audio/speech")
def speech(request: SpeechRequest) -> Response:
    if request.response_format != "pcm" or request.sample_rate != SAMPLE_RATE:
        raise HTTPException(400, "Only 48 kHz pcm is supported")
    if tts.resolve_voice_name(request.voice) is None:
        raise HTTPException(400, "Unknown voice")
    job = Job(request.input, request.voice)
    try:
        jobs.put_nowait(job)
    except queue.Full:
        raise HTTPException(429, "Too many requests")
    try:
        pcm = job.result.result(timeout=REQUEST_TIMEOUT_SECONDS)
    except FutureTimeoutError:
        job.result.cancel()
        raise HTTPException(503, "Speech took too long")
    return Response(pcm, media_type="audio/pcm")


if __name__ == "__main__":
    # Each batch size is prepared once by the engine, about 0.5 s: do it now.
    for size in range(1, MAX_BATCH + 1):
        tts.infer_batch(["Xin chào."] * size)
    threading.Thread(target=work, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8000)
