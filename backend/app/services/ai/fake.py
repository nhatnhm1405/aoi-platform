from decimal import Decimal

from app.schemas.ai import (
    CriterionScore,
    EvaluationCriterion,
    EvaluationResult,
    SpeechAudio,
    SuggestedDifficulty,
    SuggestedQuestion,
    TurnText,
)
from app.services.ai.audio import WAV_MIME_TYPE, silent_wav
from app.services.ai.base import AIService

FAKE_TRANSCRIPT = "This is a fake transcript."
FAKE_SCORE = Decimal("7.00")
FAKE_FEEDBACK = "Fake evaluation: no AI provider was called."


class FakeAIService(AIService):
    """Deterministic, offline answers. Default provider and used by all tests.

    Pass `follow_up_question` to make `decide_follow_up` ask one follow-up
    per base question (useful when testing the interview flow).
    """

    tts_provider = "fake"

    def __init__(self, follow_up_question: str | None = None) -> None:
        self.follow_up_question = follow_up_question

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        return FAKE_TRANSCRIPT if audio else ""

    def synthesize_speech(self, text: str) -> SpeechAudio:
        return SpeechAudio(data=silent_wav(), mime_type=WAV_MIME_TYPE)

    def suggest_questions(
        self,
        job_description: str,
        count: int,
        *,
        skill: str | None = None,
        difficulty: SuggestedDifficulty | None = None,
    ) -> list[SuggestedQuestion]:
        return [
            SuggestedQuestion(
                content=f"Fake question {i}?",
                skill=skill or "General",
                difficulty=difficulty or "medium",
            )
            for i in range(1, count + 1)
        ]

    def rephrase_question(self, question: str) -> str:
        return question

    def decide_follow_up(
        self,
        base_question: str,
        turns: list[TurnText],
    ) -> str | None:
        if self.follow_up_question is None:
            return None
        if any(turn.is_follow_up for turn in turns):
            return None
        return self.follow_up_question

    def evaluate(
        self,
        turns: list[TurnText],
        criteria: list[EvaluationCriterion],
        *,
        job_description: str = "",
    ) -> EvaluationResult:
        return EvaluationResult(
            scores=[
                CriterionScore(
                    criterion_id=c.criterion_id,
                    score=FAKE_SCORE,
                    comment="Fake comment.",
                )
                for c in criteria
            ],
            feedback=FAKE_FEEDBACK,
        )
