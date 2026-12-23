import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric
from sqlmodel import Field

from app.models.base import AuditMixin, pg_enum
from app.models.enums import EvaluationStatus


class Evaluation(AuditMixin, table=True):
    """AI evaluation of a session (reference only). One per session."""

    __tablename__ = "evaluations"
    __table_args__ = (
        CheckConstraint(
            "overall_score IS NULL OR (overall_score >= 0 AND overall_score <= 10)",
            name="ck_evaluations_overall_score",
        ),
        CheckConstraint(
            "status <> 'completed'"
            " OR (overall_score IS NOT NULL AND completed_at IS NOT NULL)",
            name="ck_evaluations_completed_has_result",
        ),
    )

    session_id: uuid.UUID = Field(foreign_key="interview_sessions.id", primary_key=True)
    status: EvaluationStatus = Field(
        default=EvaluationStatus.processing,
        sa_type=pg_enum(EvaluationStatus, "evaluation_status"),
        sa_column_kwargs={"server_default": EvaluationStatus.processing.value},
    )
    # Scale 0-10, computed by the backend from criterion scores and weights
    overall_score: Decimal | None = Field(
        default=None,
        sa_type=Numeric(4, 2),
    )
    feedback: str | None = Field(default=None)
    completed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
