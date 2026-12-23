"""Text to speech by a local VieNeu-TTS service; every other step is delegated."""

import logging
import time
from collections.abc import Callable

import httpx

from app.schemas.ai import (
    EvaluationCriterion,
    EvaluationResult,
    SpeechAudio,
    SuggestedDifficulty,
    SuggestedQuestion,
    TurnText,
)
from app.services.ai.audio import WAV_MIME_TYPE, pcm_to_wav
from app.services.ai.base import (
    AIInvalidResponseError,
    AIService,
    AIUnavailableError,
    LiveTranscription,
)

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48000
RETRY_DELAY_SECONDS = 0.5
TOO_MANY_REQUESTS = 429


def _is_retryable(exc: httpx.HTTPError) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == TOO_MANY_REQUESTS or status >= 500
    # A service that cannot be reached is off: trying again only makes people wait.
    return isinstance(exc, httpx.TransportError) and not isinstance(
        exc, httpx.ConnectError | httpx.ConnectTimeout
    )


class VieNeuAIService(AIService):
    """`base` for everything except speech, which VieNeu-TTS produces."""

    tts_provider = "vieneu"

    def __init__(
        self,
        base: AIService,
        client: httpx.Client,
        *,
        voice: str,
        timeout_seconds: float,
        max_retries: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._base = base
        self._client = client
        self._voice = voice
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._sleep = sleep
        self._clock = clock

    def synthesize_speech(self, text: str) -> SpeechAudio:
        attempts = self._max_retries + 1
        for attempt in range(1, attempts + 1):
            started = self._clock()
            try:
                pcm = self._request(text, deadline=started + self._timeout)
            except httpx.HTTPError as exc:
                status = (
                    exc.response.status_code
                    if isinstance(exc, httpx.HTTPStatusError)
                    else ""
                )
                logger.warning(
                    "VieNeu synthesize_speech failed (attempt %d/%d): %s %s",
                    attempt,
                    attempts,
                    type(exc).__name__,
                    status,
                )
                if attempt == attempts or not _is_retryable(exc):
                    raise AIUnavailableError("VieNeu synthesize_speech failed") from exc
                self._sleep(RETRY_DELAY_SECONDS)
                continue
            logger.info(
                "VieNeu synthesize_speech latency_ms=%d attempt=%d audio_bytes=%d",
                (self._clock() - started) * 1000,
                attempt,
                len(pcm),
            )
            if not pcm or len(pcm) % 2:
                raise AIInvalidResponseError("No audio in VieNeu response")
            return SpeechAudio(
                data=pcm_to_wav(pcm, SAMPLE_RATE), mime_type=WAV_MIME_TYPE
            )
        raise AssertionError("unreachable")  # pragma: no cover

    def _request(self, text: str, *, deadline: float) -> bytes:
        # The deadline is checked on every chunk: httpx timeouts only cover the
        # wait for a single one.
        body = {
            "model": "vieneu-v3-turbo",
            "input": text,
            "voice": self._voice,
            "response_format": "pcm",
            "sample_rate": SAMPLE_RATE,
        }
        chunks = []
        with self._client.stream(
            "POST", "/v1/audio/speech", json=body, timeout=self._timeout
        ) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                chunks.append(chunk)
                if self._clock() > deadline:
                    raise httpx.ReadTimeout("VieNeu took too long")
        return b"".join(chunks)

    # --- delegated ---

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        return self._base.transcribe(audio, mime_type)

    async def open_live_transcription(self) -> LiveTranscription:
        return await self._base.open_live_transcription()

    def suggest_questions(
        self,
        job_description: str,
        count: int,
        *,
        skill: str | None = None,
        difficulty: SuggestedDifficulty | None = None,
    ) -> list[SuggestedQuestion]:
        return self._base.suggest_questions(
            job_description, count, skill=skill, difficulty=difficulty
        )

    def rephrase_question(self, question: str) -> str:
        return self._base.rephrase_question(question)

    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        return self._base.decide_follow_up(base_question, turns)

    def evaluate(
        self,
        turns: list[TurnText],
        criteria: list[EvaluationCriterion],
        *,
        job_description: str = "",
    ) -> EvaluationResult:
        return self._base.evaluate(turns, criteria, job_description=job_description)
