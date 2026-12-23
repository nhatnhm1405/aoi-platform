import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric
from sqlmodel import Field

from app.models.base import AuditMixin


class EvaluationScore(AuditMixin, table=True):
    """Score for one criterion; each criterion has exactly one score."""

    __tablename__ = "evaluation_scores"
    __table_args__ = (
        Index("ix_evaluation_scores_session_id", "session_id"),
        CheckConstraint(
            "score >= 0 AND score <= 10", name="ck_evaluation_scores_score"
        ),
    )

    criterion_id: uuid.UUID = Field(foreign_key="session_criteria.id", primary_key=True)
    session_id: uuid.UUID = Field(foreign_key="evaluations.session_id")
    score: Decimal = Field(sa_type=Numeric(4, 2))
    comment: str | None = Field(default=None)
