import uuid

from sqlalchemy import ColumnElement, case
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, or_, select

from app.models import (
    Candidate,
    HrDecision,
    InterviewSession,
    JobPosition,
    SessionStatus,
)

CandidateRow = tuple[Candidate, str, str]


class CandidateDuplicateError(Exception):
    """The unique index rejected an active email-position pair."""


def candidate_status() -> ColumnElement[str]:
    """One expression for both list filters and displayed status (API spec 3.4)."""
    sessions = (
        InterviewSession.candidate_id == Candidate.id,
        col(InterviewSession.deleted_at).is_(None),
    )
    interviewing = (
        select(InterviewSession.id)
        .where(
            *sessions,
            col(InterviewSession.status).in_(
                [SessionStatus.open, SessionStatus.in_progress]
            ),
        )
        .correlate(Candidate)
        .exists()
    )
    latest_decision = (
        select(InterviewSession.hr_decision)
        .where(*sessions, InterviewSession.status == SessionStatus.completed)
        .order_by(
            col(InterviewSession.completed_at).desc().nulls_last(),
            col(InterviewSession.created_at).desc(),
            col(InterviewSession.id).desc(),
        )
        .limit(1)
        .correlate(Candidate)
        .scalar_subquery()
    )
    return case(
        (interviewing, "interviewing"),
        (latest_decision == HrDecision.pending, "awaiting_decision"),
        (latest_decision == HrDecision.pass_, "passed"),
        (latest_decision == HrDecision.fail, "failed"),
        else_="new",
    )


class CandidateRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, candidate_id: uuid.UUID, *, lock: bool = False) -> Candidate | None:
        query = select(Candidate).where(
            Candidate.id == candidate_id, col(Candidate.deleted_at).is_(None)
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).first()

    def describe(self, candidate_id: uuid.UUID) -> CandidateRow:
        candidate, title, status = self.session.exec(
            select(Candidate, JobPosition.title, candidate_status())
            .join(JobPosition, col(Candidate.job_position_id) == col(JobPosition.id))
            .where(Candidate.id == candidate_id)
        ).one()
        return candidate, title, status

    def list_page(
        self,
        *,
        skip: int,
        limit: int,
        job_position_id: uuid.UUID | None,
        status: str | None,
        q: str | None,
    ) -> tuple[list[CandidateRow], int]:
        conditions: list[ColumnElement[bool]] = [col(Candidate.deleted_at).is_(None)]
        derived_status = candidate_status()
        if job_position_id is not None:
            conditions.append(col(Candidate.job_position_id) == job_position_id)
        if status is not None:
            conditions.append(derived_status == status)
        if q:
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            conditions.append(
                or_(
                    col(Candidate.full_name).ilike(pattern, escape="\\"),
                    col(Candidate.email).ilike(pattern, escape="\\"),
                )
            )
        count = self.session.exec(
            select(func.count()).select_from(Candidate).where(*conditions)
        ).one()
        rows = self.session.exec(
            select(Candidate, JobPosition.title, derived_status)
            .join(JobPosition, col(Candidate.job_position_id) == col(JobPosition.id))
            .where(*conditions)
            .order_by(col(Candidate.created_at).desc(), col(Candidate.id))
            .offset(skip)
            .limit(limit)
        ).all()
        return [(c, title, state) for c, title, state in rows], count

    def sessions(self, candidate_id: uuid.UUID) -> list[InterviewSession]:
        return list(
            self.session.exec(
                select(InterviewSession)
                .where(
                    InterviewSession.candidate_id == candidate_id,
                    col(InterviewSession.deleted_at).is_(None),
                )
                .order_by(
                    col(InterviewSession.created_at).desc(), col(InterviewSession.id)
                )
            ).all()
        )

    def has_sessions(
        self, candidate_id: uuid.UUID, *, active_only: bool = False
    ) -> bool:
        query = select(InterviewSession.id).where(
            InterviewSession.candidate_id == candidate_id,
            col(InterviewSession.deleted_at).is_(None),
        )
        if active_only:
            query = query.where(
                col(InterviewSession.status).in_(
                    [SessionStatus.open, SessionStatus.in_progress]
                )
            )
        return self.session.exec(query.limit(1)).first() is not None

    def commit_cv(self) -> None:
        # The locked candidate is already tracked. Keep post-commit reads separate
        # so a failed refresh can never trigger deletion of a committed file.
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise

    def save(self, candidate: Candidate) -> Candidate:
        self.session.add(candidate)
        try:
            self.session.commit()
        except IntegrityError as error:
            self.session.rollback()
            constraint = getattr(
                getattr(error.orig, "diag", None), "constraint_name", None
            )
            if constraint == "uq_candidates_email_lower_job_position":
                raise CandidateDuplicateError from error
            raise
        self.session.refresh(candidate)
        return candidate
