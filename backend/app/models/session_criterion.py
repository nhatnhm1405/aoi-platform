import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric, text
from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin


class SessionCriterion(AuditRequiredCreatorMixin, table=True):
    """Evaluation criterion of a session.

    Active weights must sum to 100; the service checks it before the session
    is opened.
    """

    __tablename__ = "session_criteria"
    __table_args__ = (
        Index(
            "uq_session_criteria_session_name",
            "session_id",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint(
            "weight_percent > 0 AND weight_percent <= 100",
            name="ck_session_criteria_weight_percent",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    session_id: uuid.UUID = Field(foreign_key="interview_sessions.id")
    name: str = Field(max_length=100)
    description: str | None = Field(default=None)
    weight_percent: Decimal = Field(sa_type=Numeric(5, 2))
