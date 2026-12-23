from sqlmodel import Session, col, func, select

from app.models import Candidate, InterviewSession, JobPosition, SessionStatus
from app.repositories.candidate import candidate_status


class DashboardRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def position_counts(self) -> dict[str, int]:
        rows = self.session.exec(
            select(JobPosition.status, func.count())
            .where(col(JobPosition.deleted_at).is_(None))
            .group_by(JobPosition.status)
        ).all()
        return {str(status): count for status, count in rows}

    def candidate_counts(self) -> dict[str, int]:
        # Derive each profile's status once, then count profiles, not sessions.
        candidates = (
            select(candidate_status().label("status"))
            .select_from(Candidate)
            .where(col(Candidate.deleted_at).is_(None))
            .subquery()
        )
        rows = self.session.exec(
            select(candidates.c.status, func.count())
            .select_from(candidates)
            .group_by(candidates.c.status)
        ).all()
        return dict(rows)

    def session_counts(self) -> dict[str, int]:
        rows = self.session.exec(
            select(InterviewSession.status, func.count())
            .where(col(InterviewSession.deleted_at).is_(None))
            .group_by(InterviewSession.status)
        ).all()
        return {str(status): count for status, count in rows}

    def decision_counts(self) -> dict[str, int]:
        rows = self.session.exec(
            select(InterviewSession.hr_decision, func.count())
            .where(
                col(InterviewSession.deleted_at).is_(None),
                InterviewSession.status == SessionStatus.completed,
            )
            .group_by(InterviewSession.hr_decision)
        ).all()
        return {str(decision): count for decision, count in rows}
