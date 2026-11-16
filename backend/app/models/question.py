import uuid

from sqlalchemy import Index
from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin, pg_enum
from app.models.enums import QuestionDifficulty, QuestionSource, QuestionStatus


class Question(AuditRequiredCreatorMixin, table=True):
    __tablename__ = "questions"
    __table_args__ = (
        Index("ix_questions_job_position_id_status", "job_position_id", "status"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # NULL = shared question
    job_position_id: uuid.UUID | None = Field(
        default=None, foreign_key="job_positions.id"
    )
    content: str
    skill: str = Field(max_length=100)
    difficulty: QuestionDifficulty = Field(
        sa_type=pg_enum(QuestionDifficulty, "question_difficulty")
    )
    criteria: str | None = Field(default=None)
    source: QuestionSource = Field(
        default=QuestionSource.manual,
        sa_type=pg_enum(QuestionSource, "question_source"),
        sa_column_kwargs={"server_default": QuestionSource.manual.value},
    )
    status: QuestionStatus = Field(
        default=QuestionStatus.active,
        sa_type=pg_enum(QuestionStatus, "question_status"),
        sa_column_kwargs={"server_default": QuestionStatus.active.value},
    )
