import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement
from sqlmodel import Session, col, func, or_, select, update
from sqlmodel.sql.expression import SelectOfScalar

from app.models import (
    InterviewSession,
    Question,
    QuestionDifficulty,
    QuestionSource,
    QuestionStatus,
    SessionQuestion,
    SessionStatus,
    get_datetime_utc,
)


@dataclass(frozen=True)
class QuestionFilters:
    job_position_id: uuid.UUID | None = None
    shared: bool | None = None
    skill: str | None = None
    difficulty: QuestionDifficulty | None = None
    status: QuestionStatus | None = None
    source: QuestionSource | None = None
    q: str | None = None


def contains_literal(value: str) -> str:
    return (
        "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    )


class QuestionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, question_id: uuid.UUID, *, lock: bool = False) -> Question | None:
        query = select(Question).where(
            Question.id == question_id, col(Question.deleted_at).is_(None)
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(query).first()

    def list_page(
        self, *, skip: int, limit: int, filters: QuestionFilters
    ) -> tuple[list[Question], int]:
        conditions: list[ColumnElement[bool]] = [col(Question.deleted_at).is_(None)]
        if filters.job_position_id is not None:
            conditions.append(col(Question.job_position_id) == filters.job_position_id)
        if filters.shared is not None:
            conditions.append(
                col(Question.job_position_id).is_(None)
                if filters.shared
                else col(Question.job_position_id).is_not(None)
            )
        if filters.skill:
            conditions.append(
                func.lower(Question.skill) == filters.skill.strip().lower()
            )
        for column, value in (
            (col(Question.difficulty), filters.difficulty),
            (col(Question.status), filters.status),
            (col(Question.source), filters.source),
        ):
            if value is not None:
                conditions.append(column == value)
        if filters.q:
            pattern = contains_literal(filters.q)
            conditions.append(
                or_(
                    col(Question.content).ilike(pattern, escape="\\"),
                    col(Question.skill).ilike(pattern, escape="\\"),
                )
            )
        count = self.session.exec(
            select(func.count()).select_from(Question).where(*conditions)
        ).one()
        query = (
            select(Question)
            .where(*conditions)
            .order_by(col(Question.created_at).desc(), col(Question.id))
            .offset(skip)
            .limit(limit)
        )
        return list(self.session.exec(query).all()), count

    @staticmethod
    def _in_use_ids() -> SelectOfScalar[uuid.UUID]:
        return (
            select(SessionQuestion.question_id)
            .join(
                InterviewSession,
                col(InterviewSession.id) == col(SessionQuestion.session_id),
            )
            .where(
                col(SessionQuestion.deleted_at).is_(None),
                col(InterviewSession.deleted_at).is_(None),
                col(InterviewSession.status).in_(
                    [SessionStatus.draft, SessionStatus.open, SessionStatus.in_progress]
                ),
            )
        )

    def is_in_use(self, question_id: uuid.UUID) -> bool:
        query = self._in_use_ids().where(SessionQuestion.question_id == question_id)
        return self.session.exec(query.limit(1)).first() is not None

    def save_suggestions(
        self,
        questions: list[Question],
        *,
        position_id: uuid.UUID,
        user_id: uuid.UUID,
        replace_drafts: bool,
    ) -> list[Question]:
        # The caller locks the position first. Replace and insert atomically.
        try:
            if replace_drafts:
                self.session.exec(
                    update(Question)
                    .where(
                        col(Question.job_position_id) == position_id,
                        col(Question.source) == QuestionSource.ai,
                        col(Question.status) == QuestionStatus.draft,
                        col(Question.deleted_at).is_(None),
                        col(Question.id).not_in(self._in_use_ids()),
                    )
                    .values(
                        deleted_at=get_datetime_utc(),
                        deleted_by=user_id,
                        updated_by=user_id,
                    )
                )
            self.session.add_all(questions)
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        for question in questions:
            self.session.refresh(question)
        return questions

    def save(self, question: Question) -> Question:
        self.session.add(question)
        self.session.commit()
        self.session.refresh(question)
        return question
