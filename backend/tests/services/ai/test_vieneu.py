"""VieNeuAIService with a stand-in HTTP transport: no network, no model."""

import io
import json
import wave
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.schemas.ai import EvaluationCriterion, EvaluationResult, TurnText
from app.services.ai.base import AIInvalidResponseError, AIUnavailableError
from app.services.ai.factory import build_ai_service
from app.services.ai.fake import FAKE_TRANSCRIPT, FakeAIService
from app.services.ai.gemini import GeminiAIService
from app.services.ai.vieneu import VieNeuAIService

PCM = b"\x00\x01" * 480
Handler = Callable[[httpx.Request], httpx.Response]


def _service(
    handler: Handler,
    *,
    max_retries: int = 1,
    clock: Callable[[], float] = lambda: 0.0,
) -> tuple[VieNeuAIService, list[float]]:
    sleeps: list[float] = []
    service = VieNeuAIService(
        FakeAIService(follow_up_question="Why?"),
        httpx.Client(
            transport=httpx.MockTransport(handler), base_url="http://vieneu:8000"
        ),
        voice="Hải Đăng",
        timeout_seconds=8,
        max_retries=max_retries,
        sleep=sleeps.append,
        clock=clock,
    )
    return service, sleeps


def _answers(*responses: httpx.Response | Exception) -> tuple[Handler, list[Any]]:
    queue = list(responses)
    bodies: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        response = queue.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    return handler, bodies


def test_speech_is_pcm_wrapped_in_wav() -> None:
    handler, bodies = _answers(httpx.Response(200, content=PCM))
    service, _ = _service(handler)
    audio = service.synthesize_speech("Xin chào?")
    assert audio.mime_type == "audio/wav"
    with wave.open(io.BytesIO(audio.data)) as wav:
        assert wav.getframerate() == 48000
        assert wav.readframes(wav.getnframes()) == PCM
    assert bodies[0]["input"] == "Xin chào?"
    assert bodies[0]["voice"] == "Hải Đăng"
    assert bodies[0]["response_format"] == "pcm"


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(429),
        httpx.Response(503),
        httpx.ReadTimeout("too slow"),
        httpx.RemoteProtocolError("connection lost"),
    ],
)
def test_transient_failure_is_retried_once(
    failure: httpx.Response | Exception,
) -> None:
    handler, bodies = _answers(failure, httpx.Response(200, content=PCM))
    service, sleeps = _service(handler)
    assert service.synthesize_speech("Hello?").data
    assert len(bodies) == 2
    assert sleeps == [0.5]


def test_repeated_failure_is_unavailable_after_the_retry() -> None:
    handler, bodies = _answers(*[httpx.Response(503)] * 2)
    service, _ = _service(handler)
    with pytest.raises(AIUnavailableError):
        service.synthesize_speech("Hello?")
    assert len(bodies) == 2


@pytest.mark.parametrize(
    "failure",
    [httpx.ConnectError("service is off"), httpx.ConnectTimeout("no answer")],
)
def test_service_off_is_not_retried(failure: Exception) -> None:
    handler, bodies = _answers(failure)
    service, sleeps = _service(handler)
    with pytest.raises(AIUnavailableError):
        service.synthesize_speech("Hello?")
    assert len(bodies) == 1
    assert sleeps == []


def test_unknown_voice_is_not_retried() -> None:
    handler, bodies = _answers(httpx.Response(400))
    service, _ = _service(handler)
    with pytest.raises(AIUnavailableError):
        service.synthesize_speech("Hello?")
    assert len(bodies) == 1


class _Slow(httpx.SyncByteStream):
    """Keeps sending chunks while the clock runs past the timeout."""

    def __init__(self, tick: Callable[[], None]) -> None:
        self.tick = tick

    def __iter__(self) -> Iterator[bytes]:
        while True:
            self.tick()
            yield PCM


def test_slow_stream_stops_at_the_deadline() -> None:
    now = 0.0

    def tick() -> None:
        nonlocal now
        now += 3

    handler, _ = _answers(httpx.Response(200, stream=_Slow(tick)))
    service, _ = _service(handler, max_retries=0, clock=lambda: now)
    with pytest.raises(AIUnavailableError) as error:
        service.synthesize_speech("Hello?")
    assert isinstance(error.value.__cause__, httpx.ReadTimeout)
    assert now == 9


@pytest.mark.parametrize("content", [b"", b"\x00\x01\x02"], ids=["empty", "odd"])
def test_invalid_audio(content: bytes) -> None:
    handler, _ = _answers(httpx.Response(200, content=content))
    service, _ = _service(handler)
    with pytest.raises(AIInvalidResponseError):
        service.synthesize_speech("Hello?")


def test_other_steps_use_the_base_service() -> None:
    service, _ = _service(_answers()[0])
    turns = [TurnText(question_text="Q?", answer_text="A")]
    assert service.transcribe(b"audio", "audio/wav") == FAKE_TRANSCRIPT
    assert service.rephrase_question("Q?") == "Q?"
    assert service.decide_follow_up("Q?", turns) == "Why?"
    assert len(service.suggest_questions("JD", 2)) == 2
    suggestions = service.suggest_questions("JD", 1, skill="SQL", difficulty="hard")
    assert suggestions[0].skill == "SQL"
    assert suggestions[0].difficulty == "hard"
    assert service.evaluate(turns, []).feedback


# --- choice of provider ---


def _gemini_settings(**update: Any) -> Any:
    return settings.model_copy(
        update={
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": SecretStr("test-key"),
            "AI_TTS_PROVIDER": "gemini",
            **update,
        }
    )


def test_gemini_speaks_when_chosen() -> None:
    service = build_ai_service(_gemini_settings())
    assert isinstance(service, GeminiAIService)
    assert service.tts_provider == "gemini"


def test_vieneu_speaks_by_default() -> None:
    default = type(settings).model_fields["AI_TTS_PROVIDER"].default
    assert default == "vieneu"
    service = build_ai_service(_gemini_settings(AI_TTS_PROVIDER=default))
    assert isinstance(service, VieNeuAIService)
    assert service.tts_provider == "vieneu"


def test_fake_provider_ignores_the_tts_choice() -> None:
    service = build_ai_service(
        _gemini_settings(AI_PROVIDER="fake", AI_TTS_PROVIDER="vieneu")
    )
    assert isinstance(service, FakeAIService)
    assert service.tts_provider == "fake"


def test_evaluation_passes_job_description_to_base() -> None:
    seen: list[str] = []

    class Base(FakeAIService):
        def evaluate(
            self,
            turns: list[TurnText],
            criteria: list[EvaluationCriterion],
            *,
            job_description: str = "",
        ) -> EvaluationResult:
            seen.append(job_description)
            return super().evaluate(turns, criteria, job_description=job_description)

    service = VieNeuAIService(
        Base(),
        httpx.Client(base_url="http://vieneu:8000"),
        voice="test",
        timeout_seconds=8,
        max_retries=0,
    )
    assert service.evaluate([], [], job_description="Backend role").feedback
    assert seen == ["Backend role"]
