"""GeminiAIService with a stand-in client: no network, no API key."""

import io
import uuid
import wave
from decimal import Decimal
from typing import Any, cast

import httpx
import pytest
from google import genai
from google.genai import errors, types

from app.schemas.ai import EvaluationCriterion, TurnText
from app.services.ai.audio import silent_wav
from app.services.ai.base import AIInvalidResponseError, AIUnavailableError
from app.services.ai.gemini import CallLimits, GeminiAIService, GeminiLimits

Outcome = types.GenerateContentResponse | Exception


class _Models:
    def __init__(self, outcomes: list[Outcome]) -> None:
        self.outcomes = outcomes
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> types.GenerateContentResponse:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _Client:
    def __init__(self, outcomes: list[Outcome]) -> None:
        self.models = _Models(outcomes)


def _service(
    outcomes: list[Outcome], max_retries: int = 2
) -> tuple[GeminiAIService, _Models, list[float]]:
    client = _Client(outcomes)
    sleeps: list[float] = []
    service = GeminiAIService(
        cast(genai.Client, client),
        text_model="text-model",
        tts_model="tts-model",
        tts_voice="Kore",
        limits=GeminiLimits(
            stt=CallLimits(8, max_retries),
            question=CallLimits(5, max_retries),
            tts=CallLimits(8.5, max_retries),
            default=CallLimits(20, max_retries),
        ),
        sleep=sleeps.append,
    )
    return service, client.models, sleeps


def _text(text: str | None) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[types.Part(text=text)])
            )
        ],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=10, candidates_token_count=5
        ),
    )


def _audio(data: bytes, mime_type: str) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(
                            inline_data=types.Blob(data=data, mime_type=mime_type)
                        )
                    ],
                )
            )
        ]
    )


def _server_error() -> errors.ServerError:
    return errors.ServerError(503, {"error": {"message": "unavailable"}})


def _client_error(code: int) -> errors.ClientError:
    return errors.ClientError(code, {"error": {"message": "client error"}})


# --- retry and timeout ---


def test_transcribe_returns_stripped_text() -> None:
    service, models, _ = _service([_text("  Xin chào  ")])
    assert service.transcribe(b"audio", "audio/webm") == "Xin chào"
    call = models.calls[0]
    assert call["model"] == "text-model"
    assert call["contents"][0].inline_data.mime_type == "audio/webm"


def test_transcribe_empty_audio_does_not_call_gemini() -> None:
    service, models, _ = _service([])
    assert service.transcribe(b"", "audio/webm") == ""
    assert models.calls == []


def test_transcribe_silence_does_not_call_gemini() -> None:
    service, models, _ = _service([])
    assert service.transcribe(silent_wav(1300), "audio/wav") == ""
    assert models.calls == []


@pytest.mark.parametrize("marker", ["<noise>", "[silence]", "(no speech)"])
def test_transcribe_marker_only_is_empty_transcript(marker: str) -> None:
    service, _, _ = _service([_text(marker)])
    assert service.transcribe(b"audio", "audio/webm") == ""


def test_transcribe_keeps_brackets_inside_words() -> None:
    service, _, _ = _service([_text("I use List<String> here")])
    assert service.transcribe(b"audio", "audio/webm") == "I use List<String> here"


def test_transcribe_no_text_is_empty_transcript() -> None:
    service, _, _ = _service([_text(None)])
    assert service.transcribe(b"audio", "audio/webm") == ""


def test_retries_server_errors_with_backoff() -> None:
    service, models, sleeps = _service([_server_error(), _server_error(), _text("ok")])
    assert service.rephrase_question("Q?") == "ok"
    assert len(models.calls) == 3
    assert sleeps == [0.5, 1.0]


def test_gives_up_after_max_retries() -> None:
    service, models, _ = _service([_server_error()] * 3, max_retries=2)
    with pytest.raises(AIUnavailableError):
        service.rephrase_question("Q?")
    assert len(models.calls) == 3


def test_retries_rate_limit_and_timeout() -> None:
    service, models, _ = _service(
        [_client_error(429), httpx.ReadTimeout("timed out"), _text("ok")]
    )
    assert service.rephrase_question("Q?") == "ok"
    assert len(models.calls) == 3


def test_does_not_retry_other_client_errors() -> None:
    service, models, _ = _service([_client_error(400), _text("unused")])
    with pytest.raises(AIUnavailableError):
        service.rephrase_question("Q?")
    assert len(models.calls) == 1


def test_no_retry_when_max_retries_is_zero() -> None:
    service, models, _ = _service([_server_error()], max_retries=0)
    with pytest.raises(AIUnavailableError):
        service.rephrase_question("Q?")
    assert len(models.calls) == 1


def test_each_operation_has_its_own_limits() -> None:
    service, models, _ = _service(
        [_text("ok"), _text("ok"), _audio(b"mp3", "audio/mpeg"), _text("bad")]
    )
    service.transcribe(b"audio", "audio/webm")
    service.rephrase_question("Q?")
    service.synthesize_speech("Hello?")
    with pytest.raises(AIInvalidResponseError):
        service.suggest_questions("JD", 1)
    options = [call["config"].http_options for call in models.calls]
    assert [o.timeout for o in options] == [8000, 5000, 8500, 20000]
    # Gemini refuses a server deadline under 10 s.
    assert [o.headers["X-Server-Timeout"] for o in options] == ["10", "10", "10", "20"]


# --- text to speech ---


def test_tts_wraps_pcm_in_wav_with_default_voice() -> None:
    pcm = b"\x00\x01" * 240
    service, models, _ = _service([_audio(pcm, "audio/L16;codec=pcm;rate=24000")])
    audio = service.synthesize_speech("Hello?")
    assert audio.mime_type == "audio/wav"
    with wave.open(io.BytesIO(audio.data)) as wav:
        assert wav.getframerate() == 24000
        assert wav.readframes(wav.getnframes()) == pcm
    config = models.calls[0]["config"]
    assert models.calls[0]["model"] == "tts-model"
    voice = config.speech_config.voice_config.prebuilt_voice_config.voice_name
    assert voice == "Kore"


def test_tts_keeps_other_audio_formats() -> None:
    service, _, _ = _service([_audio(b"mp3", "audio/mpeg")])
    audio = service.synthesize_speech("Hello?")
    assert (audio.data, audio.mime_type) == (b"mp3", "audio/mpeg")


def test_tts_without_audio_is_invalid() -> None:
    service, _, _ = _service([_text("no audio")])
    with pytest.raises(AIInvalidResponseError):
        service.synthesize_speech("Hello?")


# --- questions ---


def test_rephrase_empty_is_invalid() -> None:
    service, _, _ = _service([_text("   ")])
    with pytest.raises(AIInvalidResponseError):
        service.rephrase_question("Q?")


def test_suggest_questions_trims_to_count() -> None:
    body = (
        '{"questions": ['
        '{"content": "Q1?", "skill": "Java", "difficulty": "easy"},'
        '{"content": "Q2?", "skill": "SQL", "difficulty": "hard"},'
        '{"content": "Q3?", "skill": "Git", "difficulty": "medium"}]}'
    )
    service, models, _ = _service([_text(body)])
    questions = service.suggest_questions("Java developer", 2)
    assert [q.content for q in questions] == ["Q1?", "Q2?"]
    config = models.calls[0]["config"]
    assert config.response_mime_type == "application/json"


def test_suggest_questions_sends_preferences_as_job_data() -> None:
    service, models, _ = _service(
        [
            _text(
                '{"questions": [{"content": "Q?", "skill": "SQL", "difficulty": "hard"}]}'
            )
        ]
    )
    service.suggest_questions("PostgreSQL developer", 1, skill="SQL", difficulty="hard")
    prompt = models.calls[0]["contents"]
    assert "PostgreSQL developer" in prompt
    assert '"skill": "SQL"' in prompt
    assert '"difficulty": "hard"' in prompt


@pytest.mark.parametrize(
    "body",
    [
        None,
        "not json",
        '{"questions": []}',
        '{"questions": [{"content": "", "skill": "Java", "difficulty": "easy"}]}',
    ],
)
def test_suggest_questions_invalid(body: str | None) -> None:
    service, _, _ = _service([_text(body)])
    with pytest.raises(AIInvalidResponseError):
        service.suggest_questions("Java developer", 2)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ('{"ask_follow_up": true, "question": " Why? "}', "Why?"),
        ('{"ask_follow_up": false, "question": "Why?"}', None),
        ('{"ask_follow_up": true, "question": " "}', None),
    ],
)
def test_decide_follow_up(body: str, expected: str | None) -> None:
    service, _, _ = _service([_text(body)])
    turns = [TurnText(question_text="Q?", answer_text="A")]
    assert service.decide_follow_up("Q?", turns) == expected


# --- evaluation ---


def _criteria() -> list[EvaluationCriterion]:
    return [
        EvaluationCriterion(
            criterion_id=uuid.uuid4(),
            name="Java",
            description="Core Java",
            weight_percent=Decimal(60),
        ),
        EvaluationCriterion(
            criterion_id=uuid.uuid4(), name="Communication", weight_percent=Decimal(40)
        ),
    ]


def _evaluation(scores: str, feedback: str = "Good") -> str:
    return f'{{"scores": [{scores}], "feedback": "{feedback}"}}'


def test_evaluate_maps_criteria_and_rounds_scores() -> None:
    criteria = _criteria()
    body = _evaluation(
        '{"criterion_no": 2, "score": 6, "comment": "Clear"},'
        '{"criterion_no": 1, "score": 7.456, "comment": "Solid"}'
    )
    service, models, _ = _service([_text(body)])
    turns = [
        TurnText(question_text="Q?", answer_text="A"),
        TurnText(question_text="More?", answer_text=None, is_follow_up=True),
    ]
    result = service.evaluate(
        turns, criteria, job_description="Backend PostgreSQL role"
    )
    scores = {s.criterion_id: s.score for s in result.scores}
    assert scores == {
        criteria[0].criterion_id: Decimal("7.46"),
        criteria[1].criterion_id: Decimal("6"),
    }
    assert result.feedback == "Good"
    prompt = models.calls[0]["contents"]
    assert "Backend PostgreSQL role" in prompt
    assert "1. Java (weight 60%): Core Java" in prompt
    assert "Answer: (no answer)" in prompt


@pytest.mark.parametrize(
    ("scores", "feedback"),
    [
        ('{"criterion_no": 1, "score": 7, "comment": "x"}', "Good"),
        (
            '{"criterion_no": 1, "score": 7, "comment": "x"},'
            '{"criterion_no": 1, "score": 7, "comment": "x"}',
            "Good",
        ),
        (
            '{"criterion_no": 1, "score": 7, "comment": "x"},'
            '{"criterion_no": 3, "score": 7, "comment": "x"}',
            "Good",
        ),
        (
            '{"criterion_no": 1, "score": 11, "comment": "x"},'
            '{"criterion_no": 2, "score": 7, "comment": "x"}',
            "Good",
        ),
        (
            '{"criterion_no": 1, "score": 7, "comment": "x"},'
            '{"criterion_no": 2, "score": 7, "comment": "x"}',
            " ",
        ),
    ],
    ids=["missing", "duplicate", "unknown", "out-of-range", "blank-feedback"],
)
def test_evaluate_invalid(scores: str, feedback: str) -> None:
    service, _, _ = _service([_text(_evaluation(scores, feedback))])
    with pytest.raises(AIInvalidResponseError):
        service.evaluate([TurnText(question_text="Q?", answer_text="A")], _criteria())
