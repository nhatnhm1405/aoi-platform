import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, false
from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin, pg_enum
from app.models.enums import HrDecision, SessionStatus


class InterviewSession(AuditRequiredCreatorMixin, table=True):
    __tablename__ = "interview_sessions"
    __table_args__ = (
        Index("ix_interview_sessions_candidate_id", "candidate_id"),
        Index("ix_interview_sessions_status_created_at", "status", "created_at"),
        CheckConstraint(
            "question_count > 0", name="ck_interview_sessions_question_count"
        ),
        CheckConstraint(
            "duration_minutes > 0", name="ck_interview_sessions_duration_minutes"
        ),
        CheckConstraint(
            "available_until IS NULL OR available_from IS NULL"
            " OR available_until > available_from",
            name="ck_interview_sessions_available_range",
        ),
        CheckConstraint(
            "hr_decision = 'pending'"
            " OR (decided_by IS NOT NULL AND decided_at IS NOT NULL)",
            name="ck_interview_sessions_decision_complete",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    candidate_id: uuid.UUID = Field(foreign_key="candidates.id")
    status: SessionStatus = Field(
        default=SessionStatus.draft,
        sa_type=pg_enum(SessionStatus, "session_status"),
        sa_column_kwargs={"server_default": SessionStatus.draft.value},
    )
    # SHA-256 hex of the link token; generated when the session is opened
    access_token_hash: str | None = Field(default=None, max_length=64, unique=True)
    available_from: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    available_until: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    question_count: int
    duration_minutes: int
    require_camera: bool = Field(
        default=False, sa_column_kwargs={"server_default": false()}
    )
    started_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    completed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    hr_decision: HrDecision = Field(
        default=HrDecision.pending,
        sa_type=pg_enum(HrDecision, "hr_decision"),
        sa_column_kwargs={"server_default": HrDecision.pending.value},
    )
    hr_note: str | None = Field(default=None)
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    decided_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
