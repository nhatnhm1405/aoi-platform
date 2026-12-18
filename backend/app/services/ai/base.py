"""The AI services interface: the only way the app talks to an AI provider.

Interview flow, evaluation and business APIs depend on `AIService`, never on
a provider SDK. Implementations: `FakeAIService` (default, used by tests) and
`GeminiAIService`, picked with `AI_PROVIDER`; `VieNeuAIService` replaces the speech
of Gemini unless `AI_TTS_PROVIDER=gemini`.
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass

from app.schemas.ai import (
    EvaluationCriterion,
    EvaluationResult,
    SpeechAudio,
    SuggestedDifficulty,
    SuggestedQuestion,
    TurnText,
)


class AIError(Exception):
    """Base class for AI services errors."""


class AIUnavailableError(AIError):
    """The provider failed, timed out or refused the call after retries."""


class AIInvalidResponseError(AIError):
    """The provider answered, but not in the expected structure."""


@dataclass(frozen=True)
class LiveText:
    """The whole answer heard so far; `final` once the audio has ended."""

    text: str
    final: bool = False


class LiveTranscription(ABC):
    """One answer streamed to a live speech to text provider (issue #111).

    Send 16 kHz mono 16-bit little-endian PCM with `send_audio`, then
    `end_audio`. `texts` yields the running text while the candidate speaks
    and ends with one `LiveText(final=True)`. It raises `AIUnavailableError`
    if the provider fails before the final text. Always `close` it.
    """

    @abstractmethod
    async def send_audio(self, pcm: bytes) -> None: ...

    @abstractmethod
    async def end_audio(self) -> None: ...

    @abstractmethod
    def texts(self) -> AsyncIterator[LiveText]: ...

    @abstractmethod
    async def close(self) -> None: ...


class AIService(ABC):
    # Who produces the speech, shown by the development demo.
    tts_provider: str

    @abstractmethod
    def transcribe(self, audio: bytes, mime_type: str) -> str:
        """Speech to text. Returns the stripped transcript, `""` if no speech."""

    @abstractmethod
    async def open_live_transcription(self) -> LiveTranscription:
        """Start live speech to text for one answer.

        Raises `AIUnavailableError` when the provider cannot be reached.
        """

    @abstractmethod
    def synthesize_speech(self, text: str) -> SpeechAudio:
        """Text to speech with the one default voice."""

    @abstractmethod
    def suggest_questions(
        self,
        job_description: str,
        count: int,
        *,
        skill: str | None = None,
        difficulty: SuggestedDifficulty | None = None,
    ) -> list[SuggestedQuestion]:
        """Propose `count` interview questions from a job description (UC-09)."""

    @abstractmethod
    def rephrase_question(self, question: str) -> str:
        """Phrase a bank question naturally for the candidate, same meaning."""

    @abstractmethod
    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        """Return a follow-up question, or `None` to move on.

        `turns` are the answered turns of the current base question, oldest
        first (the base question itself, then earlier follow-ups).
        """

    @abstractmethod
    def evaluate(
        self,
        turns: list[TurnText],
        criteria: list[EvaluationCriterion],
        *,
        job_description: str = "",
    ) -> EvaluationResult:
        """Score the transcript 0-10 on every criterion, with feedback."""


def ensure_complete_evaluation(
    result: EvaluationResult, criteria: list[EvaluationCriterion]
) -> EvaluationResult:
    """Check there is exactly one score for every criterion, and nothing else."""
    expected = {c.criterion_id for c in criteria}
    returned = [s.criterion_id for s in result.scores]
    if len(returned) != len(set(returned)) or set(returned) != expected:
        raise AIInvalidResponseError("Evaluation does not score every criterion once")
    if not result.feedback.strip():
        raise AIInvalidResponseError("Evaluation has no feedback")
    return result
