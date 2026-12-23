import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, false, func
from sqlmodel import Field

from app.models.base import AuditMixin, get_datetime_utc, pg_enum
from app.models.enums import AnswerMode


class InterviewTurn(AuditMixin, table=True):
    """One asked question and its answer; also the checkpoint of a session."""

    __tablename__ = "interview_turns"
    __table_args__ = (
        Index("uq_interview_turns_session_turn", "session_id", "turn_no", unique=True),
        Index("ix_interview_turns_session_id_question_id", "session_id", "question_id"),
        CheckConstraint("turn_no > 0", name="ck_interview_turns_turn_no"),
        CheckConstraint(
            "answered_at IS NULL"
            " OR (answer_text IS NOT NULL AND answer_mode IS NOT NULL)",
            name="ck_interview_turns_answer_complete",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    session_id: uuid.UUID = Field(foreign_key="interview_sessions.id")
    turn_no: int
    # Source question; an AI follow-up carries the id of the question it follows
    question_id: uuid.UUID = Field(foreign_key="questions.id")
    is_follow_up: bool = Field(
        default=False, sa_column_kwargs={"server_default": false()}
    )
    question_text: str
    answer_text: str | None = Field(default=None)
    answer_mode: AnswerMode | None = Field(
        default=None,
        sa_type=pg_enum(AnswerMode, "answer_mode"),
    )
    asked_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    answered_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
