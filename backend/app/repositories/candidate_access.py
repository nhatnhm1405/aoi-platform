import uuid
from datetime import datetime

from sqlmodel import Session, col, func, select, update

from app.models import (
    Candidate,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    SessionStatus,
)
from app.repositories.session_lifecycle import complete_overdue


class CandidateAccessRepository:
    """Reads for the candidate link (issue #22); never exposes HR-only data."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def by_token_hash(self, token_hash: str) -> InterviewSession | None:
        return self.session.exec(
            select(InterviewSession)
            .where(
                InterviewSession.access_token_hash == token_hash,
                col(InterviewSession.deleted_at).is_(None),
            )
            .execution_options(populate_existing=True)
        ).first()

    def complete_if_overdue(self, session_id: uuid.UUID, now: datetime) -> None:
        complete_overdue(self.session, now, session_id=session_id)
        self.session.commit()

    def expire_if_overdue(self, session_id: uuid.UUID, now: datetime) -> None:
        # The status condition keeps this safe next to the sweep and HR writes.
        self.session.exec(
            update(InterviewSession)
            .where(
                col(InterviewSession.id) == session_id,
                col(InterviewSession.status) == SessionStatus.open,
                col(InterviewSession.available_until).is_not(None),
                col(InterviewSession.available_until) <= now,
            )
            .values(status=SessionStatus.expired, updated_at=now, updated_by=None)
        )
        self.session.commit()

    def candidate(self, candidate_id: uuid.UUID) -> Candidate:
        return self.session.exec(
            select(Candidate).where(Candidate.id == candidate_id)
        ).one()

    def position(self, position_id: uuid.UUID) -> JobPosition:
        return self.session.exec(
            select(JobPosition).where(JobPosition.id == position_id)
        ).one()

    def answered_base(self, session_id: uuid.UUID) -> int:
        return self.session.exec(
            select(func.count())
            .select_from(InterviewTurn)
            .where(
                InterviewTurn.session_id == session_id,
                col(InterviewTurn.deleted_at).is_(None),
                col(InterviewTurn.answered_at).is_not(None),
                col(InterviewTurn.is_follow_up).is_(False),
            )
        ).one()
