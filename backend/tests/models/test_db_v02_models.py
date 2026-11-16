from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import (
    AnswerMode,
    Candidate,
    Evaluation,
    EvaluationScore,
    EvaluationStatus,
    HrDecision,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    JobStatus,
    Question,
    QuestionDifficulty,
    QuestionSource,
    QuestionStatus,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    User,
    UserRole,
    get_datetime_utc,
)
from tests.utils.utils import random_email, random_lower_string


def _user(db: Session) -> User:
    user = User(
        email=random_email(),
        password_hash="x",
        full_name="HR One",
        role=UserRole.hr,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _position(db: Session, hr: User) -> JobPosition:
    position = JobPosition(title=random_lower_string(), created_by=hr.id)
    db.add(position)
    db.commit()
    db.refresh(position)
    return position


def _candidate(db: Session, hr: User, position: JobPosition, email: str) -> Candidate:
    candidate = Candidate(
        full_name="Cand",
        email=email,
        job_position_id=position.id,
        created_by=hr.id,
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


def test_create_one_row_per_table(db: Session) -> None:
    hr = _user(db)
    assert hr.is_active is True
    assert hr.is_superuser is False
    assert hr.created_at is not None
    assert hr.created_by is None
    assert hr.deleted_at is None

    position = _position(db, hr)
    assert position.status == JobStatus.open

    candidate = _candidate(db, hr, position, random_email())

    question = Question(
        job_position_id=position.id,
        content="Explain dependency injection.",
        skill="Backend",
        difficulty=QuestionDifficulty.medium,
        created_by=hr.id,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    assert question.source == QuestionSource.manual
    assert question.status == QuestionStatus.active

    session = InterviewSession(
        candidate_id=candidate.id,
        question_count=1,
        duration_minutes=30,
        created_by=hr.id,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    assert session.status == SessionStatus.draft
    assert session.hr_decision == HrDecision.pending
    assert session.require_camera is False

    session_question = SessionQuestion(
        session_id=session.id, question_id=question.id, order_no=1, created_by=hr.id
    )
    criterion = SessionCriterion(
        session_id=session.id,
        name="Communication",
        weight_percent=Decimal("100"),
        created_by=hr.id,
    )
    turn = InterviewTurn(
        session_id=session.id,
        turn_no=1,
        question_id=question.id,
        question_text=question.content,
        answer_text="Because ...",
        answer_mode=AnswerMode.text,
        answered_at=get_datetime_utc(),
    )
    evaluation = Evaluation(session_id=session.id)
    db.add_all([session_question, criterion, turn, evaluation])
    db.commit()
    db.refresh(criterion)
    db.refresh(evaluation)
    assert evaluation.status == EvaluationStatus.processing

    score = EvaluationScore(
        criterion_id=criterion.id,
        session_id=evaluation.session_id,
        score=Decimal("7.50"),
    )
    db.add(score)
    db.commit()
    db.refresh(score)
    assert score.score == Decimal("7.50")
    assert score.created_at is not None


def test_candidate_email_unique_per_position_case_insensitive(db: Session) -> None:
    hr = _user(db)
    position = _position(db, hr)
    other_position = _position(db, hr)
    email = random_email()
    _candidate(db, hr, position, email)

    # Same email on another position is allowed
    _candidate(db, hr, other_position, email)

    with pytest.raises(IntegrityError):
        _candidate(db, hr, position, email.upper())
    db.rollback()


def test_candidate_email_reusable_after_soft_delete(db: Session) -> None:
    hr = _user(db)
    position = _position(db, hr)
    email = random_email()
    first = _candidate(db, hr, position, email)
    first.deleted_at = get_datetime_utc()
    first.deleted_by = hr.id
    db.add(first)
    db.commit()

    again = _candidate(db, hr, position, email)
    assert again.id != first.id


def test_session_check_constraints(db: Session) -> None:
    hr = _user(db)
    candidate = _candidate(db, hr, _position(db, hr), random_email())
    bad = InterviewSession(
        candidate_id=candidate.id,
        question_count=0,
        duration_minutes=30,
        created_by=hr.id,
    )
    db.add(bad)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    decided_without_actor = InterviewSession(
        candidate_id=candidate.id,
        question_count=1,
        duration_minutes=30,
        hr_decision=HrDecision.pass_,
        created_by=hr.id,
    )
    db.add(decided_without_actor)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_user_email_unique_among_active_users(db: Session) -> None:
    hr = _user(db)
    duplicate = User(
        email=hr.email.upper(),
        password_hash="x",
        full_name="Dup",
        role=UserRole.admin,
    )
    db.add(duplicate)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
