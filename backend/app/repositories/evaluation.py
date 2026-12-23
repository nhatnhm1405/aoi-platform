"""Evaluation persistence and PostgreSQL job locks (no extra queue/schema)."""

import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import Engine, text
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, delete, select

from app.models import (
    Candidate,
    Evaluation,
    EvaluationScore,
    EvaluationStatus,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    SessionCriterion,
    SessionStatus,
)
from app.schemas.ai import CriterionScore, EvaluationCriterion, TurnText

DISPATCH_KEY = "evaluation_dispatch"


def prepare_evaluation(session: Session, session_id: uuid.UUID, now: datetime) -> None:
    """Enqueue inside the completion transaction; the last answer must be flushed."""
    session.flush()
    answered = session.exec(
        select(InterviewTurn.id)
        .where(
            InterviewTurn.session_id == session_id,
            col(InterviewTurn.deleted_at).is_(None),
            col(InterviewTurn.answered_at).is_not(None),
        )
        .limit(1)
    ).first()
    if answered is None:
        return
    inserted = (
        session.connection()
        .execute(
            insert(Evaluation)
            .values(
                session_id=session_id,
                status=EvaluationStatus.processing,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(index_elements=["session_id"])
            .returning(col(Evaluation.session_id))
        )
        .scalar_one_or_none()
    )
    if inserted is not None:
        dispatch: Callable[[uuid.UUID, datetime], None] | None = session.info.get(
            DISPATCH_KEY
        )
        if dispatch is not None:
            dispatch(session_id, now)


class EvaluationInputs(NamedTuple):
    turns: list[TurnText]
    criteria: list[EvaluationCriterion]
    job_description: str
    answered_base: int
    answered_total: int
    question_count: int


class EvaluationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, session_id: uuid.UUID, *, lock: bool = False) -> Evaluation | None:
        query = (
            select(Evaluation)
            .where(
                Evaluation.session_id == session_id,
                col(Evaluation.deleted_at).is_(None),
            )
            .execution_options(populate_existing=True)
        )
        if lock:
            query = query.with_for_update()
        return self.session.exec(query).first()

    def interview(
        self, session_id: uuid.UUID, *, lock: bool = False
    ) -> InterviewSession | None:
        query = (
            select(InterviewSession)
            .where(
                InterviewSession.id == session_id,
                col(InterviewSession.deleted_at).is_(None),
            )
            .execution_options(populate_existing=True)
        )
        if lock:
            query = query.with_for_update()
        return self.session.exec(query).first()

    def inputs(self, session_id: uuid.UUID) -> EvaluationInputs | None:
        interview = self.interview(session_id)
        if interview is None or interview.status != SessionStatus.completed:
            return None
        candidate = self.session.get(Candidate, interview.candidate_id)
        position = (
            self.session.get(JobPosition, candidate.job_position_id)
            if candidate
            else None
        )
        turns = list(
            self.session.exec(
                select(InterviewTurn)
                .where(
                    InterviewTurn.session_id == session_id,
                    col(InterviewTurn.deleted_at).is_(None),
                )
                .order_by(col(InterviewTurn.turn_no))
            ).all()
        )
        criteria = [
            EvaluationCriterion(
                criterion_id=c.id,
                name=c.name,
                description=c.description,
                weight_percent=c.weight_percent,
            )
            for c in self.session.exec(
                select(SessionCriterion)
                .where(
                    SessionCriterion.session_id == session_id,
                    col(SessionCriterion.deleted_at).is_(None),
                )
                .order_by(col(SessionCriterion.id))
            ).all()
        ]
        return EvaluationInputs(
            turns=[
                TurnText(
                    question_text=t.question_text,
                    answer_text=t.answer_text if t.answered_at is not None else None,
                    is_follow_up=t.is_follow_up,
                )
                for t in turns
            ],
            criteria=criteria,
            job_description=(position.description or "") if position else "",
            answered_base=sum(
                t.answered_at is not None and not t.is_follow_up for t in turns
            ),
            answered_total=sum(t.answered_at is not None for t in turns),
            question_count=interview.question_count,
        )

    def clear_scores(self, session_id: uuid.UUID) -> None:
        self.session.exec(
            delete(EvaluationScore).where(col(EvaluationScore.session_id) == session_id)
        )

    def replace_scores(
        self, session_id: uuid.UUID, scores: list[CriterionScore]
    ) -> None:
        self.clear_scores(session_id)
        for score in scores:
            self.session.add(
                EvaluationScore(
                    criterion_id=score.criterion_id,
                    session_id=session_id,
                    score=score.score,
                    comment=score.comment,
                )
            )

    def save(self, evaluation: Evaluation) -> None:
        self.session.add(evaluation)

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

    def dispatch(self, session_id: uuid.UUID, generation: datetime) -> None:
        dispatch: Callable[[uuid.UUID, datetime], None] | None = self.session.info.get(
            DISPATCH_KEY
        )
        if dispatch is not None:
            dispatch(session_id, generation)

    def pending(self) -> list[tuple[uuid.UUID, datetime]]:
        return list(
            self.session.exec(
                select(Evaluation.session_id, Evaluation.updated_at)
                .where(
                    Evaluation.status == EvaluationStatus.processing,
                    col(Evaluation.deleted_at).is_(None),
                )
                .order_by(col(Evaluation.created_at), col(Evaluation.session_id))
            ).all()
        )


@contextmanager
def evaluation_lock(engine: Engine, session_id: uuid.UUID) -> Iterator[Session | None]:
    """A connection-scoped lock spans the AI call without an open transaction.

    All workers and startup recovery share it. Always unlock before returning the
    connection to the pool, including exceptions/rollback. A collision only delays
    an unrelated job until the next sweep.
    """
    key = int.from_bytes(session_id.bytes[:8], signed=True)
    with engine.connect() as connection:
        acquired = bool(
            connection.execute(
                text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
            ).scalar_one()
        )
        connection.commit()
        try:
            if acquired:
                with Session(connection) as session:
                    yield session
            else:
                yield None
        finally:
            if acquired:
                try:
                    connection.rollback()
                    connection.execute(
                        text("SELECT pg_advisory_unlock(:key)"), {"key": key}
                    )
                    connection.commit()
                except Exception:
                    connection.invalidate()
                    raise
