"""Inputs and outputs of the AI services layer (issue #10).

These are internal data shapes passed between services and the AI adapter,
not request or response bodies of an endpoint.
"""

import uuid
from decimal import Decimal
from typing import Literal

from sqlmodel import Field, SQLModel


class SpeechAudio(SQLModel):
    data: bytes
    mime_type: str


SuggestedDifficulty = Literal["easy", "medium", "hard"]


class SuggestedQuestion(SQLModel):
    content: str = Field(min_length=1)
    skill: str = Field(min_length=1, max_length=100)
    # Same values as `QuestionDifficulty` in `app.models.enums`.
    difficulty: SuggestedDifficulty


class TurnText(SQLModel):
    """One question and its answer, as stored in `interview_turns`."""

    question_text: str
    answer_text: str | None = None
    is_follow_up: bool = False


class EvaluationCriterion(SQLModel):
    criterion_id: uuid.UUID
    name: str
    description: str | None = None
    weight_percent: Decimal


class CriterionScore(SQLModel):
    criterion_id: uuid.UUID
    score: Decimal = Field(ge=0, le=10, max_digits=4, decimal_places=2)
    comment: str


class EvaluationResult(SQLModel):
    """Per-criterion scores and overall feedback.

    The overall score is not part of the AI result: the backend computes it
    from these scores and the criteria weights.
    """

    scores: list[CriterionScore]
    feedback: str = Field(min_length=1)
