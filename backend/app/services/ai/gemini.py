"""Gemini implementation of `AIService`: STT, LLM and TTS through one API key."""

import logging
import time
from collections.abc import Callable
from decimal import Decimal
from typing import Literal, Self

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.schemas.ai import (
    CriterionScore,
    EvaluationCriterion,
    EvaluationResult,
    SpeechAudio,
    SuggestedQuestion,
    TurnText,
)
from app.services.ai import prompts
from app.services.ai.audio import WAV_MIME_TYPE, pcm_rate_from_mime, pcm_to_wav
from app.services.ai.base import (
    AIInvalidResponseError,
    AIService,
    AIUnavailableError,
    ensure_complete_evaluation,
)

logger = logging.getLogger(__name__)

RETRY_BASE_DELAY_SECONDS = 0.5
TOO_MANY_REQUESTS = 429


# Structured outputs requested from Gemini (internal, mapped to app schemas).
class _Question(BaseModel):
    content: str
    skill: str
    difficulty: Literal["easy", "medium", "hard"]


class _Questions(BaseModel):
    questions: list[_Question]


class _FollowUp(BaseModel):
    ask_follow_up: bool
    question: str


class _Score(BaseModel):
    criterion_no: int
    score: float
    comment: str


class _Evaluation(BaseModel):
    scores: list[_Score]
    feedback: str


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, errors.ServerError):
        return True
    if isinstance(exc, errors.ClientError):
        return exc.code == TOO_MANY_REQUESTS
    # Timeouts and connection errors from the underlying HTTP client.
    return isinstance(exc, httpx.TransportError)


class GeminiAIService(AIService):
    def __init__(
        self,
        client: genai.Client,
        *,
        text_model: str,
        tts_model: str,
        tts_voice: str,
        max_retries: int,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._text_model = text_model
        self._tts_model = tts_model
        self._tts_voice = tts_voice
        self._max_retries = max_retries
        self._sleep = sleep

    @classmethod
    def from_settings(cls, config: Settings) -> Self:
        if config.GEMINI_API_KEY is None:
            raise ValueError("GEMINI_API_KEY is not set")
        client = genai.Client(
            api_key=config.GEMINI_API_KEY.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=int(config.AI_TIMEOUT_SECONDS * 1000)
            ),
        )
        return cls(
            client,
            text_model=config.GEMINI_TEXT_MODEL,
            tts_model=config.GEMINI_TTS_MODEL,
            tts_voice=config.GEMINI_TTS_VOICE,
            max_retries=config.AI_MAX_RETRIES,
        )

    # --- AIService ---

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        if not audio:
            return ""
        response = self._generate(
            "transcribe",
            self._text_model,
            [
                types.Part.from_bytes(data=audio, mime_type=mime_type),
                prompts.TRANSCRIBE_USER,
            ],
            types.GenerateContentConfig(
                system_instruction=prompts.TRANSCRIBE_SYSTEM, temperature=0
            ),
        )
        return (response.text or "").strip()

    def synthesize_speech(self, text: str) -> SpeechAudio:
        response = self._generate(
            "synthesize_speech",
            self._tts_model,
            text,
            types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=self._tts_voice
                        )
                    )
                ),
            ),
        )
        blob = _first_inline_data(response)
        mime_type = (blob.mime_type or "").lower()
        data = blob.data or b""
        # Gemini TTS returns raw 16-bit PCM; browsers need a WAV container.
        if mime_type.startswith("audio/l16") or "pcm" in mime_type:
            return SpeechAudio(
                data=pcm_to_wav(data, pcm_rate_from_mime(mime_type)),
                mime_type=WAV_MIME_TYPE,
            )
        return SpeechAudio(data=data, mime_type=mime_type or WAV_MIME_TYPE)

    def suggest_questions(
        self, job_description: str, count: int
    ) -> list[SuggestedQuestion]:
        result = self._generate_json(
            "suggest_questions",
            prompts.SUGGEST_SYSTEM,
            prompts.suggest_user(job_description, count),
            _Questions,
            temperature=0.7,
        )
        try:
            questions = [
                SuggestedQuestion.model_validate(q.model_dump())
                for q in result.questions[:count]
            ]
        except ValidationError as exc:
            raise AIInvalidResponseError("Invalid suggested question") from exc
        if not questions:
            raise AIInvalidResponseError("No question suggested")
        return questions

    def rephrase_question(self, question: str) -> str:
        response = self._generate(
            "rephrase_question",
            self._text_model,
            question,
            types.GenerateContentConfig(
                system_instruction=prompts.REPHRASE_SYSTEM, temperature=0.5
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise AIInvalidResponseError("Empty rephrased question")
        return text

    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        result = self._generate_json(
            "decide_follow_up",
            prompts.FOLLOW_UP_SYSTEM,
            prompts.follow_up_user(base_question, turns),
            _FollowUp,
            temperature=0.5,
        )
        question = result.question.strip()
        return question if result.ask_follow_up and question else None

    def evaluate(
        self, turns: list[TurnText], criteria: list[EvaluationCriterion]
    ) -> EvaluationResult:
        result = self._generate_json(
            "evaluate",
            prompts.EVALUATE_SYSTEM,
            prompts.evaluate_user(turns, criteria),
            _Evaluation,
            temperature=0.2,
        )
        by_no = dict(enumerate(criteria, start=1))
        try:
            scores = [
                CriterionScore(
                    criterion_id=by_no[s.criterion_no].criterion_id,
                    score=round(Decimal(str(s.score)), 2),
                    comment=s.comment,
                )
                for s in result.scores
            ]
            evaluation = EvaluationResult(scores=scores, feedback=result.feedback)
        except (KeyError, ValidationError) as exc:
            raise AIInvalidResponseError("Invalid evaluation result") from exc
        return ensure_complete_evaluation(evaluation, criteria)

    # --- helpers ---

    def _generate_json[T: BaseModel](
        self,
        operation: str,
        system_instruction: str,
        contents: str,
        schema: type[T],
        *,
        temperature: float,
    ) -> T:
        response = self._generate(
            operation,
            self._text_model,
            contents,
            types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=temperature,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        if not response.text:
            raise AIInvalidResponseError(f"Empty response for {operation}")
        try:
            return schema.model_validate_json(response.text)
        except ValidationError as exc:
            raise AIInvalidResponseError(f"Invalid JSON for {operation}") from exc

    def _generate(
        self,
        operation: str,
        model: str,
        contents: types.ContentListUnion,
        config: types.GenerateContentConfig,
    ) -> types.GenerateContentResponse:
        """Call Gemini with a limited retry on transient errors.

        The per-request timeout is set on the client (`AI_TIMEOUT_SECONDS`).
        Only usage figures are logged, never prompts, answers or the key.
        """
        attempts = self._max_retries + 1
        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            try:
                response = self._client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except (errors.APIError, httpx.HTTPError) as exc:
                code = getattr(exc, "code", None)
                logger.warning(
                    "Gemini %s failed (attempt %d/%d): %s %s",
                    operation,
                    attempt,
                    attempts,
                    type(exc).__name__,
                    code or "",
                )
                if attempt == attempts or not _is_retryable(exc):
                    raise AIUnavailableError(f"Gemini {operation} failed") from exc
                self._sleep(RETRY_BASE_DELAY_SECONDS * 2 ** (attempt - 1))
                continue
            _log_usage(operation, model, response, started, attempt)
            return response
        raise AssertionError("unreachable")  # pragma: no cover


def _first_inline_data(response: types.GenerateContentResponse) -> types.Blob:
    for candidate in response.candidates or []:
        for part in (candidate.content.parts if candidate.content else None) or []:
            if part.inline_data and part.inline_data.data:
                return part.inline_data
    raise AIInvalidResponseError("No audio in TTS response")


def _log_usage(
    operation: str,
    model: str,
    response: types.GenerateContentResponse,
    started: float,
    attempt: int,
) -> None:
    usage = response.usage_metadata
    logger.info(
        "Gemini %s model=%s latency_ms=%d attempt=%d "
        "prompt_tokens=%s output_tokens=%s thoughts_tokens=%s",
        operation,
        model,
        (time.perf_counter() - started) * 1000,
        attempt,
        usage.prompt_token_count if usage else None,
        usage.candidates_token_count if usage else None,
        usage.thoughts_token_count if usage else None,
    )
