"""Candidate REST turn and answer contracts."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator
from sqlmodel import SQLModel

from app.models import AnswerMode
from app.schemas.candidate_access import CandidateProgress


class TextAnswerRequest(SQLModel):
    text: str = Field(min_length=1, max_length=5000)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class InterviewTurnPublic(SQLModel):
    turn_id: uuid.UUID
    turn_no: int
    is_follow_up: bool
    question_text: str
    audio_url: str
    progress: CandidateProgress
    ends_at: datetime
    remaining_seconds: int
    server_time: datetime


class AnsweredTurn(SQLModel):
    turn_id: uuid.UUID
    answer_text: str
    answer_mode: AnswerMode


class InterviewAnswerResult(SQLModel):
    answered_turn: AnsweredTurn
    session_state: Literal["in_progress", "completed"]
    next_turn: InterviewTurnPublic | None
