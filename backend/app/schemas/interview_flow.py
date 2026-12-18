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


# A 5-minute voice answer is far below this.
MAX_LIVE_ANSWER_CHARS = 20000


class LiveAnswerRequest(SQLModel):
    """The final text of the live WebSocket, exactly as it was sent."""

    text: str = Field(min_length=1, max_length=MAX_LIVE_ANSWER_CHARS)
    signature: str = Field(min_length=1, max_length=200)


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
