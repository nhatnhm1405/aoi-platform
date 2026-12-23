import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Event

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core.db import engine
from app.core.errors import AppError
from app.models import (
    Candidate,
    JobPosition,
    JobStatus,
    Question,
    QuestionStatus,
    SessionQuestion,
    UserRole,
    get_datetime_utc,
)
from app.repositories.candidate import CandidateRepository
from app.repositories.interview_session import InterviewSessionRepository
from app.repositories.job_position import JobPositionRepository
from app.repositories.question import QuestionRepository
from app.schemas.candidate import CandidateUpdate
from app.schemas.interview_session import SessionCreate, SessionQuestionsInput
from app.services.candidate import CandidateService
from app.services.interview_session import InterviewSessionService
from app.services.question import QuestionService
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import make_user
from tests.utils.candidate import make_candidate, make_position, make_session


def service(db: Session) -> InterviewSessionService:
    return InterviewSessionService(
        InterviewSessionRepository(db),
        CandidateRepository(db),
        JobPositionRepository(db),
    )


@pytest.mark.parametrize("change", ["archive", "delete", "move"])
def test_selection_waits_for_question_change(db: Session, change: str) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    other = make_position(db, hr)
    interview = make_session(db, make_candidate(db, hr, position))
    question = make_question(db, hr)
    user_id, session_id, question_id, other_id = (
        hr.id,
        interview.id,
        question.id,
        other.id,
    )
    ready = Event()

    def select_question() -> str:
        with Session(engine) as connection:
            # Keep a stale object alive: the lock must refresh the identity map.
            cached = connection.get(Question, question_id)
            assert cached is not None and cached.status == QuestionStatus.active
            ready.set()
            try:
                service(connection).set_questions(
                    session_id,
                    SessionQuestionsInput(question_ids=[question_id]),
                    user_id,
                )
                return "selected"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        row = writer.exec(
            select(Question).where(Question.id == question_id).with_for_update()
        ).one()
        future = executor.submit(select_question)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            if change == "archive":
                row.status = QuestionStatus.archived
            elif change == "delete":
                row.deleted_at = get_datetime_utc()
            else:
                row.job_position_id = other_id
            writer.add(row)
            writer.commit()
            assert future.result(timeout=5) == "QUESTION_NOT_USABLE"
        finally:
            writer.rollback()
    assert not db.exec(
        select(SessionQuestion).where(SessionQuestion.session_id == session_id)
    ).all()


def test_question_delete_waits_for_selection_then_reports_in_use(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_session(db, make_candidate(db, hr, make_position(db, hr)))
    question = make_question(db, hr)
    session_id, question_id, user_id = interview.id, question.id, hr.id
    ready = Event()

    class UncommittedRepository(InterviewSessionRepository):
        def commit(self) -> None:
            self.flush()

    def delete() -> str:
        with Session(engine) as connection:
            ready.set()
            try:
                QuestionService(
                    QuestionRepository(connection), JobPositionRepository(connection)
                ).delete(question_id, user_id)
                return "deleted"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        api = InterviewSessionService(
            UncommittedRepository(writer),
            CandidateRepository(writer),
            JobPositionRepository(writer),
        )
        api.set_questions(
            session_id, SessionQuestionsInput(question_ids=[question_id]), user_id
        )
        future = executor.submit(delete)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            writer.commit()
            assert future.result(timeout=5) == "QUESTION_IN_USE"
        finally:
            writer.rollback()


@pytest.mark.parametrize(
    "change",
    ["candidate_delete", "candidate_move", "position_close", "position_delete"],
)
def test_create_waits_for_candidate_and_position_changes(
    db: Session, change: str
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    other = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    user_id, candidate_id, position_id, other_id = (
        hr.id,
        candidate.id,
        position.id,
        other.id,
    )
    ready = Event()

    def create() -> str:
        with Session(engine) as connection:
            cached_candidate = CandidateRepository(connection).get(candidate_id)
            cached_position = JobPositionRepository(connection).get(position_id)
            assert cached_candidate is not None and cached_position is not None
            ready.set()
            try:
                result = service(connection).create(
                    SessionCreate(
                        candidate_id=candidate_id, question_count=1, duration_minutes=10
                    ),
                    user_id,
                )
                return str(result.job_position.id)
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        row: Candidate | JobPosition | None
        if change.startswith("candidate"):
            row = CandidateRepository(writer).get(candidate_id, lock=True)
            assert row is not None
        else:
            row = JobPositionRepository(writer).get(position_id, lock=True)
            assert row is not None
        future = executor.submit(create)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            if change == "candidate_move":
                row.job_position_id = other_id
            elif change.endswith("delete"):
                row.deleted_at = get_datetime_utc()
            else:
                row.status = JobStatus.closed
            writer.add(row)
            writer.commit()
            expected = (
                str(other_id)
                if change == "candidate_move"
                else "JOB_POSITION_CLOSED"
                if change == "position_close"
                else "NOT_FOUND"
            )
            assert future.result(timeout=5) == expected
        finally:
            writer.rollback()


def test_creating_session_blocks_concurrent_candidate_move(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    position, other = make_position(db, hr), make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    candidate_id, user_id, other_id = candidate.id, hr.id, other.id
    ready = Event()

    class UncommittedRepository(InterviewSessionRepository):
        def commit(self) -> None:
            self.flush()

    def move() -> str:
        with Session(engine) as connection:
            ready.set()
            try:
                CandidateService(
                    CandidateRepository(connection), JobPositionRepository(connection)
                ).update(
                    candidate_id, CandidateUpdate(job_position_id=other_id), user_id
                )
                return "moved"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        api = InterviewSessionService(
            UncommittedRepository(writer),
            CandidateRepository(writer),
            JobPositionRepository(writer),
        )
        api.create(
            SessionCreate(
                candidate_id=candidate_id, question_count=1, duration_minutes=10
            ),
            user_id,
        )
        future = executor.submit(move)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            writer.commit()
            assert future.result(timeout=5) == "CANDIDATE_HAS_SESSIONS"
        finally:
            writer.rollback()


def test_question_replacement_rolls_back_if_commit_fails(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_session(db, make_candidate(db, hr, make_position(db, hr)))
    first, second = make_question(db, hr), make_question(db, hr)
    user_id, session_id, first_id, second_id = hr.id, interview.id, first.id, second.id
    service(db).set_questions(
        session_id, SessionQuestionsInput(question_ids=[first_id]), user_id
    )

    class FailingRepository(InterviewSessionRepository):
        def commit(self) -> None:
            # A real DB error after old links were flushed, before commit.
            self.session.add(
                SessionQuestion(
                    session_id=session_id,
                    question_id=uuid.uuid4(),
                    order_no=99,
                    created_by=user_id,
                )
            )
            super().commit()

    with Session(engine) as connection:
        api = InterviewSessionService(
            FailingRepository(connection),
            CandidateRepository(connection),
            JobPositionRepository(connection),
        )
        with pytest.raises(IntegrityError):
            api.set_questions(
                session_id, SessionQuestionsInput(question_ids=[second_id]), user_id
            )
        connection.rollback()
    db.expire_all()
    links = db.exec(
        select(SessionQuestion).where(
            SessionQuestion.session_id == session_id,
            col(SessionQuestion.deleted_at).is_(None),
        )
    ).all()
    assert [link.question_id for link in links] == [first_id]


def test_concurrent_replacements_are_serialized(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_session(db, make_candidate(db, hr, make_position(db, hr)))
    questions = [make_question(db, hr) for _ in range(3)]
    user_id, session_id = hr.id, interview.id
    first = [question.id for question in questions[:2]]
    second = [question.id for question in reversed(questions[1:])]
    ready = Event()

    class UncommittedRepository(InterviewSessionRepository):
        def commit(self) -> None:
            self.flush()

    def replace() -> list[uuid.UUID]:
        with Session(engine) as connection:
            ready.set()
            detail = service(connection).set_questions(
                session_id, SessionQuestionsInput(question_ids=second), user_id
            )
            return [question.question_id for question in detail.questions]

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        api = InterviewSessionService(
            UncommittedRepository(writer),
            CandidateRepository(writer),
            JobPositionRepository(writer),
        )
        api.set_questions(
            session_id, SessionQuestionsInput(question_ids=first), user_id
        )
        future = executor.submit(replace)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            writer.commit()
            assert future.result(timeout=5) == second
        finally:
            writer.rollback()
    assert [
        question.question_id for question in service(db).get(session_id).questions
    ] == second
