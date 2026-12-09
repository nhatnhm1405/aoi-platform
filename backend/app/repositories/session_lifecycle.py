import uuid
from datetime import datetime, timedelta

from sqlmodel import Session, col, update

from app.core.config import settings
from app.models import InterviewSession, SessionStatus


def complete_overdue(
    session: Session, now: datetime, *, session_id: uuid.UUID | None = None
) -> None:
    """Conditional UPDATE serializes with answers/start, including multiple sweepers.

    Completion/evaluation dispatch is deliberately separate: issue #27 owns AI
    evaluation. No processing evaluation is left behind without a worker.
    """
    ends_at = col(InterviewSession.started_at) + (
        col(InterviewSession.duration_minutes) * timedelta(minutes=1)
    )
    query = update(InterviewSession).where(
        col(InterviewSession.status) == SessionStatus.in_progress,
        col(InterviewSession.deleted_at).is_(None),
        col(InterviewSession.started_at).is_not(None),
        ends_at + timedelta(seconds=settings.ANSWER_GRACE_SECONDS) < now,
    )
    if session_id is not None:
        query = query.where(col(InterviewSession.id) == session_id)
    session.exec(
        query.values(
            status=SessionStatus.completed,
            completed_at=ends_at,
            updated_at=now,
            updated_by=None,
        ).execution_options(synchronize_session=False)
    )
