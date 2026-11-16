import uuid

from sqlalchemy import Index, text
from sqlmodel import Field

from app.models.base import AuditRequiredCreatorMixin


class SessionQuestion(AuditRequiredCreatorMixin, table=True):
    """Question set HR selected for a session."""

    __tablename__ = "session_questions"
    __table_args__ = (
        Index(
            "uq_session_questions_session_order",
            "session_id",
            "order_no",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    session_id: uuid.UUID = Field(foreign_key="interview_sessions.id", primary_key=True)
    question_id: uuid.UUID = Field(foreign_key="questions.id", primary_key=True)
    order_no: int
