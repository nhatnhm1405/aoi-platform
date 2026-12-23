import uuid
from datetime import datetime

from sqlmodel import Session

from app.models import (
    Candidate,
    HrDecision,
    InterviewSession,
    JobPosition,
    SessionStatus,
    User,
    get_datetime_utc,
)


def make_position(db: Session, user: User) -> JobPosition:
    position = JobPosition(title=f"Position {uuid.uuid4()}", created_by=user.id)
    db.add(position)
    db.commit()
    db.refresh(position)
    return position


def make_candidate(db: Session, user: User, position: JobPosition) -> Candidate:
    candidate = Candidate(
        full_name=f"Candidate {uuid.uuid4()}",
        email=f"{uuid.uuid4()}@example.com",
        job_position_id=position.id,
        created_by=user.id,
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


def make_session(
    db: Session,
    candidate: Candidate,
    *,
    status: SessionStatus = SessionStatus.draft,
    decision: HrDecision = HrDecision.pending,
    completed_at: datetime | None = None,
    deleted: bool = False,
) -> InterviewSession:
    now = get_datetime_utc()
    session = InterviewSession(
        candidate_id=candidate.id,
        created_by=candidate.created_by,
        question_count=1,
        duration_minutes=10,
        status=status,
        hr_decision=decision,
        completed_at=completed_at,
        decided_by=candidate.created_by if decision != HrDecision.pending else None,
        decided_at=now if decision != HrDecision.pending else None,
        deleted_at=now if deleted else None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session
