import uuid
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import ColumnElement, Integer, cast
from sqlmodel import Session, col, func, select, update

from app.models import (
    Candidate,
    Evaluation,
    EvaluationScore,
    EvaluationStatus,
    HrDecision,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    Question,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    User,
)
from app.repositories.session_lifecycle import complete_overdue


class SessionRow(NamedTuple):
    session: InterviewSession
    candidate: Candidate
    position: JobPosition
    evaluation_status: EvaluationStatus | None
    answered_base: int
    answered_total: int


class InterviewSessionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def expire_due(self, now: datetime) -> None:
        """Persist overdue completion and expire unused entry windows (spec 5.2).

        Conditional updates serialize with Start, answers and the sweep.
        """
        self.complete_due(now)
        self.session.exec(
            update(InterviewSession)
            .where(
                col(InterviewSession.status) == SessionStatus.open,
                col(InterviewSession.deleted_at).is_(None),
                col(InterviewSession.available_until).is_not(None),
                col(InterviewSession.available_until) <= now,
            )
            .values(status=SessionStatus.expired, updated_at=now, updated_by=None)
        )

    def complete_due(
        self, now: datetime, *, session_id: uuid.UUID | None = None
    ) -> None:
        complete_overdue(self.session, now, session_id=session_id)

    def list_page(
        self,
        *,
        skip: int,
        limit: int,
        status: SessionStatus | None,
        job_position_id: uuid.UUID | None,
        candidate_id: uuid.UUID | None,
        hr_decision: HrDecision | None,
        evaluation_status: EvaluationStatus | None,
    ) -> tuple[list[SessionRow], int]:
        conditions: list[ColumnElement[bool]] = [
            col(InterviewSession.deleted_at).is_(None)
        ]
        if status is not None:
            conditions.append(col(InterviewSession.status) == status)
        if job_position_id is not None:
            conditions.append(col(Candidate.job_position_id) == job_position_id)
        if candidate_id is not None:
            conditions.append(col(InterviewSession.candidate_id) == candidate_id)
        if hr_decision is not None:
            conditions.append(col(InterviewSession.hr_decision) == hr_decision)
        if evaluation_status is not None:
            conditions.append(col(Evaluation.status) == evaluation_status)

        # Sessions of soft-deleted candidates stay in the history, so Candidate has
        # no deleted_at filter. A soft-deleted evaluation counts as no evaluation.
        candidate_join = col(Candidate.id) == col(InterviewSession.candidate_id)
        evaluation_join = (col(Evaluation.session_id) == col(InterviewSession.id)) & (
            col(Evaluation.deleted_at).is_(None)
        )
        count = self.session.exec(
            select(func.count())
            .select_from(InterviewSession)
            .join(Candidate, candidate_join)
            .outerjoin(Evaluation, evaluation_join)
            .where(*conditions)
        ).one()

        rows = self.session.exec(
            select(InterviewSession, Candidate, JobPosition, Evaluation)
            .join(Candidate, candidate_join)
            .join(JobPosition, col(JobPosition.id) == col(Candidate.job_position_id))
            .outerjoin(Evaluation, evaluation_join)
            .where(*conditions)
            .order_by(col(InterviewSession.created_at).desc(), col(InterviewSession.id))
            .offset(skip)
            .limit(limit)
        ).all()
        progress = self.answered_counts([session.id for session, *_ in rows])
        return [
            SessionRow(
                session,
                candidate,
                position,
                evaluation.status if evaluation is not None else None,
                *progress.get(session.id, (0, 0)),
            )
            for session, candidate, position, evaluation in rows
        ], count

    def answered_counts(
        self, session_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, tuple[int, int]]:
        """Answered base turns and all answered turns per session, in one query."""
        if not session_ids:
            return {}
        rows = self.session.exec(
            select(
                col(InterviewTurn.session_id),
                func.sum(cast(~col(InterviewTurn.is_follow_up), Integer)),
                func.count(),
            )
            .where(
                col(InterviewTurn.session_id).in_(session_ids),
                col(InterviewTurn.deleted_at).is_(None),
                col(InterviewTurn.answered_at).is_not(None),
            )
            .group_by(col(InterviewTurn.session_id))
        ).all()
        return {session_id: (base, total) for session_id, base, total in rows}

    def get(
        self, session_id: uuid.UUID, *, lock: bool = False
    ) -> InterviewSession | None:
        query = select(InterviewSession).where(
            InterviewSession.id == session_id,
            col(InterviewSession.deleted_at).is_(None),
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).first()

    def candidate(self, candidate_id: uuid.UUID, *, lock: bool = False) -> Candidate:
        # Existing sessions retain their history when a candidate is soft deleted.
        query = select(Candidate).where(Candidate.id == candidate_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).one()

    def position(self, position_id: uuid.UUID, *, lock: bool = False) -> JobPosition:
        query = select(JobPosition).where(JobPosition.id == position_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).one()

    def lock_questions(self, ids: list[uuid.UUID]) -> list[Question]:
        # Include deleted questions so all requested rows participate in the lock.
        # Stable order prevents two overlapping selections from deadlocking.
        return list(
            self.session.exec(
                select(Question)
                .where(col(Question.id).in_(ids))
                .order_by(col(Question.id))
                .with_for_update()
                .execution_options(populate_existing=True)
            ).all()
        )

    def question_links(self, session_id: uuid.UUID) -> list[SessionQuestion]:
        return list(
            self.session.exec(
                select(SessionQuestion).where(SessionQuestion.session_id == session_id)
            ).all()
        )

    def questions(
        self, session_id: uuid.UUID
    ) -> list[tuple[SessionQuestion, Question]]:
        rows = self.session.exec(
            select(SessionQuestion, Question)
            .join(Question, col(Question.id) == col(SessionQuestion.question_id))
            .where(
                SessionQuestion.session_id == session_id,
                col(SessionQuestion.deleted_at).is_(None),
            )
            .order_by(col(SessionQuestion.order_no))
        ).all()
        return [(link, question) for link, question in rows]

    def criteria(self, session_id: uuid.UUID) -> list[SessionCriterion]:
        return list(
            self.session.exec(
                select(SessionCriterion)
                .where(
                    SessionCriterion.session_id == session_id,
                    col(SessionCriterion.deleted_at).is_(None),
                )
                .order_by(col(SessionCriterion.created_at), col(SessionCriterion.id))
            ).all()
        )

    def decision_author(self, user_id: uuid.UUID) -> str | None:
        return self.session.exec(
            select(User.full_name).where(User.id == user_id)
        ).first()

    def transcript(self, session_id: uuid.UUID) -> list[tuple[int, InterviewTurn]]:
        rows = self.session.exec(
            select(SessionQuestion.order_no, InterviewTurn)
            .join_from(
                InterviewTurn,
                SessionQuestion,
                (col(SessionQuestion.question_id) == col(InterviewTurn.question_id))
                & (col(SessionQuestion.session_id) == col(InterviewTurn.session_id)),
            )
            .where(
                InterviewTurn.session_id == session_id,
                col(InterviewTurn.deleted_at).is_(None),
                col(SessionQuestion.deleted_at).is_(None),
            )
            .order_by(col(SessionQuestion.order_no), col(InterviewTurn.turn_no))
        )
        return [(order, turn) for order, turn in rows]

    def scores(
        self, session_id: uuid.UUID
    ) -> list[tuple[SessionCriterion, EvaluationScore]]:
        rows = self.session.exec(
            select(SessionCriterion, EvaluationScore)
            .join(
                EvaluationScore,
                col(EvaluationScore.criterion_id) == col(SessionCriterion.id),
            )
            .where(
                SessionCriterion.session_id == session_id,
                EvaluationScore.session_id == session_id,
                col(SessionCriterion.deleted_at).is_(None),
                col(EvaluationScore.deleted_at).is_(None),
            )
            .order_by(col(SessionCriterion.created_at), col(SessionCriterion.id))
        )
        return [(criterion, score) for criterion, score in rows]

    def answered_turns(self, session_id: uuid.UUID) -> list[InterviewTurn]:
        return list(
            self.session.exec(
                select(InterviewTurn).where(
                    InterviewTurn.session_id == session_id,
                    col(InterviewTurn.deleted_at).is_(None),
                    col(InterviewTurn.answered_at).is_not(None),
                )
            ).all()
        )

    def evaluation(self, session_id: uuid.UUID) -> Evaluation | None:
        return self.session.exec(
            select(Evaluation).where(
                Evaluation.session_id == session_id,
                col(Evaluation.deleted_at).is_(None),
            )
        ).first()

    def add(self, row: InterviewSession | SessionQuestion | SessionCriterion) -> None:
        self.session.add(row)

    def flush(self) -> None:
        self.session.flush()

    def commit(self) -> None:
        self.session.commit()
