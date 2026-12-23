import uuid
from datetime import datetime, timedelta

from sqlmodel import Session, col, update

from app.core.config import settings
from app.models import InterviewSession, SessionStatus
from app.repositories.evaluation import prepare_evaluation


def complete_overdue(
    session: Session, now: datetime, *, session_id: uuid.UUID | None = None
) -> None:
    """Conditional UPDATE serializes with answers/start, including multiple sweepers.

    Enqueue evaluation in the same transaction as completion. The caller commits
    before any background worker reads the transcript.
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
    completed = (
        session.connection()
        .execute(
            query.values(
                status=SessionStatus.completed,
                completed_at=ends_at,
                updated_at=now,
                updated_by=None,
            )
            .returning(col(InterviewSession.id))
            .execution_options(synchronize_session=False)
        )
        .scalars()
        .all()
    )
    for completed_id in completed:
        prepare_evaluation(session, completed_id, now)
