import uuid
from datetime import datetime
from typing import Literal

from sqlmodel import SQLModel

from app.models import AnswerMode, EvaluationStatus


class TranscriptTurn(SQLModel):
    turn_no: int
    is_follow_up: bool
    question_text: str
    answer_text: str | None
    answer_mode: AnswerMode | None
    asked_at: datetime
    answered_at: datetime | None


class TranscriptGroup(SQLModel):
    question_id: uuid.UUID
    order_no: int
    turns: list[TranscriptTurn]


class SessionTranscript(SQLModel):
    groups: list[TranscriptGroup]


class CriterionResult(SQLModel):
    criterion_id: uuid.UUID
    name: str
    weight_percent: float
    score: float
    comment: str | None


class EvaluationReport(SQLModel):
    status: EvaluationStatus | None
    overall_score: float | None = None
    feedback: str | None = None
    completed_at: datetime | None = None
    answered_count: int
    scores: list[CriterionResult]


class DecisionInput(SQLModel):
    decision: Literal["pass", "fail"]
    note: str | None = None
