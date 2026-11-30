import uuid

from sqlmodel import Session, col, select

from app.models import (
    Candidate,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    Question,
    SessionCriterion,
    SessionQuestion,
)


class InterviewSessionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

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

    def candidate(self, candidate_id: uuid.UUID) -> Candidate:
        # Existing sessions retain their history when a candidate is soft deleted.
        return self.session.exec(
            select(Candidate).where(Candidate.id == candidate_id)
        ).one()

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
