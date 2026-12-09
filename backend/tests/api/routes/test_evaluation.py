"""Issue #27: real PostgreSQL transactions, background dispatch and job races."""

import uuid
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal
from threading import Event
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, col, select

from app.api.deps import get_ai_service
from app.core.config import settings
from app.core.db import engine
from app.core.errors import AppError
from app.main import app, expire_sessions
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
    SessionCriterion,
    SessionStatus,
    UserRole,
    get_datetime_utc,
)
from app.repositories.evaluation import (
    EvaluationRepository,
    evaluation_lock,
    prepare_evaluation,
)
from app.repositories.session_lifecycle import complete_overdue
from app.schemas.ai import (
    CriterionScore,
    EvaluationCriterion,
    EvaluationResult,
    TurnText,
)
from app.services.ai.base import AIUnavailableError
from app.services.ai.fake import FakeAIService
from app.services.evaluation import (
    EvaluationService,
    recover_processing_evaluations,
    run_evaluation,
    run_pending_evaluations,
)
from tests.api.routes.test_interview_flow import configured
from tests.api.test_permissions import headers_for, make_user

ROOT = settings.API_V1_STR


@pytest.fixture(autouse=True)
def isolate_worker(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    # Module tests drive the periodic worker explicitly; request jobs still run.
    monkeypatch.setattr("app.main.run_pending_evaluations", lambda _ai: None)
    app.dependency_overrides[get_ai_service] = lambda: FakeAIService()
    yield
    app.dependency_overrides.pop(get_ai_service, None)


def completed(
    db: Session, *, answered: int = 1, count: int = 2
) -> tuple[uuid.UUID, str, datetime]:
    interview, token, questions = configured(db, count=count)
    now = get_datetime_utc()
    interview.status = SessionStatus.completed
    interview.started_at = now - timedelta(minutes=11)
    interview.completed_at = now - timedelta(minutes=1)
    db.add(interview)
    candidate = db.get(Candidate, interview.candidate_id)
    assert candidate is not None
    position = db.get(JobPosition, candidate.job_position_id)
    assert position is not None
    position.description = "JD for evaluation: PostgreSQL and APIs"
    db.add(position)
    criterion = db.exec(
        select(SessionCriterion).where(SessionCriterion.session_id == interview.id)
    ).one()
    criterion.weight_percent = Decimal(60)
    db.add(criterion)
    db.add(
        SessionCriterion(
            session_id=interview.id,
            name="Communication",
            weight_percent=Decimal(40),
            created_by=interview.created_by,
        )
    )
    for index, question in enumerate(questions):
        db.add(
            InterviewTurn(
                session_id=interview.id,
                question_id=question.id,
                turn_no=index + 1,
                question_text=question.content,
                answer_text="Persisted evidence" if index < answered else None,
                answer_mode=AnswerMode.text if index < answered else None,
                answered_at=now if index < answered else None,
            )
        )
    prepare_evaluation(db, interview.id, now)
    db.commit()
    return interview.id, token, now


def evaluation(db: Session, session_id: uuid.UUID) -> Evaluation:
    db.expire_all()
    result = db.get(Evaluation, session_id)
    assert result is not None
    return result


def scores(db: Session, session_id: uuid.UUID) -> list[EvaluationScore]:
    db.expire_all()
    return list(
        db.exec(
            select(EvaluationScore).where(EvaluationScore.session_id == session_id)
        ).all()
    )


class RecordingAI(FakeAIService):
    calls = 0
    job_description = ""
    turns: list[TurnText]

    def evaluate(
        self,
        turns: list[TurnText],
        criteria: list[EvaluationCriterion],
        *,
        job_description: str = "",
    ) -> EvaluationResult:
        self.calls += 1
        self.job_description = job_description
        self.turns = turns
        return EvaluationResult(
            scores=[
                CriterionScore(
                    criterion_id=c.criterion_id,
                    score=Decimal("8.25")
                    if c.weight_percent == 60
                    else Decimal("6.50"),
                    comment="Evidence comment",
                )
                for c in criteria
            ],
            feedback="Evidence feedback",
        )


def test_weighted_scores_context_missing_data_and_idempotence(db: Session) -> None:
    session_id, _, generation = completed(db)
    ai = RecordingAI()
    run_evaluation(session_id, generation, ai)
    result = evaluation(db, session_id)
    assert result.status == EvaluationStatus.completed
    assert result.overall_score == Decimal("7.55")
    assert result.completed_at is not None
    assert result.feedback and "1/2" in result.feedback
    assert len(scores(db, session_id)) == 2
    assert ai.job_description == "JD for evaluation: PostgreSQL and APIs"
    assert len(ai.turns) == 2 and ai.turns[1].answer_text is None
    run_evaluation(session_id, generation, ai)
    assert ai.calls == 1 and len(scores(db, session_id)) == 2


def test_no_answers_creates_no_evaluation(db: Session) -> None:
    session_id, _, _ = completed(db, answered=0)
    assert db.get(Evaluation, session_id) is None
    assert (
        len(
            db.exec(
                select(InterviewTurn).where(InterviewTurn.session_id == session_id)
            ).all()
        )
        == 2
    )


@pytest.mark.parametrize(
    "kind",
    [
        "unavailable",
        "missing",
        "duplicate",
        "foreign",
        "empty_feedback",
        "out_of_range",
    ],
)
def test_invalid_ai_fails_without_losing_transcript(
    db: Session, kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    session_id, _, generation = completed(db)

    class BadAI(RecordingAI):
        def evaluate(
            self,
            turns: list[TurnText],
            criteria: list[EvaluationCriterion],
            *,
            job_description: str = "",
        ) -> EvaluationResult:
            if kind == "unavailable":
                raise AIUnavailableError("secret transcript must not be logged")
            result = super().evaluate(turns, criteria, job_description=job_description)
            if kind == "missing":
                result.scores.pop()
            if kind == "duplicate":
                result.scores[1] = result.scores[0]
            if kind == "foreign":
                result.scores[0].criterion_id = uuid.uuid4()
            if kind == "empty_feedback":
                result.feedback = "   "
            if kind == "out_of_range":
                result.scores[0].score = Decimal(11)
            return result

    run_evaluation(session_id, generation, BadAI())
    result = evaluation(db, session_id)
    assert result.status == EvaluationStatus.failed
    assert result.overall_score is None
    assert result.feedback is None
    assert result.completed_at is None
    assert scores(db, session_id) == []
    turns = db.exec(
        select(InterviewTurn).where(InterviewTurn.session_id == session_id)
    ).all()
    assert (
        turns[0].answer_text == "Persisted evidence"
        and turns[0].answer_mode == AnswerMode.text
    )
    assert "secret transcript" not in caplog.text


def test_db_write_failure_rolls_back_all_scores(db: Session) -> None:
    session_id, _, generation = completed(db)
    calls = 0

    def fail_second(_mapper: Any, _connection: Any, _target: Any) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("injected insert failure")

    event.listen(EvaluationScore, "before_insert", fail_second)
    try:
        run_evaluation(session_id, generation, RecordingAI())
    finally:
        event.remove(EvaluationScore, "before_insert", fail_second)
    assert evaluation(db, session_id).status == EvaluationStatus.failed
    assert scores(db, session_id) == []


def test_retry_contract_overwrites_scores_and_preserves_decision(
    client: TestClient, db: Session
) -> None:
    session_id, _, generation = completed(db)
    result = evaluation(db, session_id)
    result.status = EvaluationStatus.failed
    db.add(result)
    criterion = db.exec(
        select(SessionCriterion).where(SessionCriterion.session_id == session_id)
    ).first()
    assert criterion is not None
    db.add(
        EvaluationScore(
            session_id=session_id, criterion_id=criterion.id, score=Decimal(1)
        )
    )
    db.commit()
    before = db.get(InterviewSession, session_id)
    assert before is not None
    hr = make_user(db, UserRole.hr)
    before.hr_decision = HrDecision.pass_
    before.hr_note = "HR decision kept across retry"
    before.decided_by = hr.id
    before.decided_at = get_datetime_utc()
    db.add(before)
    db.commit()
    decision = (
        before.hr_decision,
        before.hr_note,
        before.decided_by,
        before.decided_at,
    )
    headers = headers_for(hr)
    response = client.post(
        f"{ROOT}/sessions/{session_id}/evaluation/retry", headers=headers
    )
    assert response.status_code == 202 and response.json() == {"status": "processing"}
    result = evaluation(db, session_id)
    assert result.status == EvaluationStatus.completed and result.updated_by == hr.id
    assert len(scores(db, session_id)) == 2 and all(
        s.score != 1 for s in scores(db, session_id)
    )
    db.refresh(before)
    assert (
        before.hr_decision,
        before.hr_note,
        before.decided_by,
        before.decided_at,
    ) == decision
    assert (
        client.post(
            f"{ROOT}/sessions/{session_id}/evaluation/retry", headers=headers
        ).json()["detail"]["code"]
        == "EVALUATION_NOT_RETRYABLE"
    )
    # A stale task captured before retry cannot change the new result.
    run_evaluation(session_id, generation, RecordingAI())
    assert evaluation(db, session_id).status == EvaluationStatus.completed


@pytest.mark.parametrize("role", ["anonymous", "admin", "candidate"])
def test_retry_role_permissions(client: TestClient, db: Session, role: str) -> None:
    session_id, token, _ = completed(db)
    headers = (
        headers_for(make_user(db, UserRole.admin))
        if role == "admin"
        else {"X-Session-Token": token}
        if role == "candidate"
        else {}
    )
    response = client.post(
        f"{ROOT}/sessions/{session_id}/evaluation/retry", headers=headers
    )
    assert response.status_code == (403 if role == "admin" else 401)


@pytest.mark.parametrize("state", ["processing", "completed", "missing", "deleted"])
def test_retry_invalid_states(client: TestClient, db: Session, state: str) -> None:
    session_id, _, generation = completed(db, answered=0 if state == "missing" else 1)
    if state == "completed":
        run_evaluation(session_id, generation, RecordingAI())
    if state == "deleted":
        interview = db.get(InterviewSession, session_id)
        assert interview is not None
        interview.deleted_at = get_datetime_utc()
        db.add(interview)
        db.commit()
    response = client.post(
        f"{ROOT}/sessions/{session_id}/evaluation/retry",
        headers=headers_for(make_user(db, UserRole.hr)),
    )
    assert response.status_code == (404 if state == "deleted" else 409)


def test_sweep_and_startup_recovery(db: Session) -> None:
    session_id, _, generation = completed(db)
    recover_processing_evaluations()
    assert evaluation(db, session_id).status == EvaluationStatus.failed
    run_evaluation(session_id, generation, RecordingAI())
    assert evaluation(db, session_id).status == EvaluationStatus.failed
    second_id, _, _ = completed(db)
    run_pending_evaluations(RecordingAI())
    assert evaluation(db, second_id).status == EvaluationStatus.completed


def test_two_workers_and_startup_do_not_interrupt_live_ai(db: Session) -> None:
    session_id, _, generation = completed(db)
    entered, release = Event(), Event()

    class SlowAI(RecordingAI):
        def evaluate(
            self,
            turns: list[TurnText],
            criteria: list[EvaluationCriterion],
            *,
            job_description: str = "",
        ) -> EvaluationResult:
            entered.set()
            assert release.wait(10)
            return super().evaluate(turns, criteria, job_description=job_description)

    ai = SlowAI()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run_evaluation, session_id, generation, ai)
        try:
            assert entered.wait(10)
            pool.submit(run_evaluation, session_id, generation, ai).result(timeout=5)
            recover_processing_evaluations()
            assert evaluation(db, session_id).status == EvaluationStatus.processing
            # No row lock is held during the AI call.
            with Session(engine) as other:
                row = other.exec(
                    select(Evaluation)
                    .where(Evaluation.session_id == session_id)
                    .with_for_update(nowait=True)
                ).one()
                assert row.status == EvaluationStatus.processing
        finally:
            release.set()
        first.result(timeout=10)
    assert (
        ai.calls == 1
        and evaluation(db, session_id).status == EvaluationStatus.completed
    )


def test_stale_worker_cannot_overwrite_new_generation(db: Session) -> None:
    session_id, _, generation = completed(db)

    class ReplaceGeneration(RecordingAI):
        def evaluate(
            self,
            turns: list[TurnText],
            criteria: list[EvaluationCriterion],
            *,
            job_description: str = "",
        ) -> EvaluationResult:
            with Session(engine) as other:
                row = other.get(Evaluation, session_id)
                assert row is not None
                row.updated_at = generation + timedelta(seconds=1)
                other.add(row)
                other.commit()
            return super().evaluate(turns, criteria, job_description=job_description)

    run_evaluation(session_id, generation, ReplaceGeneration())
    assert evaluation(db, session_id).status == EvaluationStatus.processing
    assert scores(db, session_id) == []


def test_two_retries_only_one_is_accepted(db: Session) -> None:
    session_id, _, _ = completed(db)
    row = evaluation(db, session_id)
    row.status = EvaluationStatus.failed
    db.add(row)
    db.commit()
    interview = db.get(InterviewSession, session_id)
    assert interview is not None
    hr_id = interview.created_by

    def retry() -> str:
        with Session(engine) as other:
            try:
                EvaluationService(EvaluationRepository(other)).retry(session_id, hr_id)
                return "accepted"
            except AppError:
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(retry), pool.submit(retry)]
        assert sorted(f.result(timeout=10) for f in futures) == ["accepted", "rejected"]


@pytest.mark.parametrize(
    "path",
    ["candidate", "current", "detail", "list", "dashboard", "sweep", "late_answer"],
)
def test_timeout_paths_enqueue_and_dispatch(
    client: TestClient, db: Session, path: str
) -> None:
    session_id, token, _ = completed(db)
    existing = db.get(Evaluation, session_id)
    assert existing is not None
    db.delete(existing)
    interview = db.get(InterviewSession, session_id)
    assert interview is not None
    interview.status = SessionStatus.in_progress
    interview.completed_at = None
    db.add(interview)
    db.commit()
    headers = {"X-Session-Token": token}
    if path == "candidate":
        response = client.get(f"{ROOT}/candidate/session", headers=headers)
    elif path == "current":
        response = client.get(f"{ROOT}/candidate/session/current-turn", headers=headers)
    elif path == "late_answer":
        turn = db.exec(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session_id)
            .order_by(col(InterviewTurn.turn_no).desc())
        ).first()
        assert turn is not None
        response = client.post(
            f"{ROOT}/candidate/turns/{turn.id}/answer/text",
            headers=headers,
            json={"text": "too late"},
        )
    elif path == "sweep":
        expire_sessions()
        run_pending_evaluations(RecordingAI())
        response = None
    else:
        url = (
            f"{ROOT}/sessions/{session_id}"
            if path == "detail"
            else f"{ROOT}/sessions/"
            if path == "list"
            else f"{ROOT}/dashboard/summary"
        )
        response = client.get(url, headers=headers_for(make_user(db, UserRole.hr)))
    if response is not None:
        assert response.status_code == (
            409 if path in ("current", "late_answer") else 200
        ), response.text
    assert evaluation(db, session_id).status == EvaluationStatus.completed


def test_last_http_answer_dispatches_job(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "INTERVIEW_MAX_FOLLOW_UPS", 0)
    interview, token, _ = configured(db, count=1)
    headers = {"X-Session-Token": token}
    started = client.post(f"{ROOT}/candidate/session/start", headers=headers)
    assert started.status_code == 200
    response = client.post(
        f"{ROOT}/candidate/turns/{started.json()['turn_id']}/answer/text",
        headers=headers,
        json={"text": "Answer evidence"},
    )
    assert (
        response.status_code == 200 and response.json()["session_state"] == "completed"
    )
    assert evaluation(db, interview.id).status == EvaluationStatus.completed


def test_enqueue_rolls_back_with_completion(db: Session) -> None:
    session_id, _, _ = completed(db)
    row = db.get(Evaluation, session_id)
    assert row is not None
    db.delete(row)
    interview = db.get(InterviewSession, session_id)
    assert interview is not None
    interview.status = SessionStatus.in_progress
    interview.completed_at = None
    db.add(interview)
    db.commit()
    with Session(engine) as other:
        complete_overdue(other, get_datetime_utc(), session_id=session_id)
        assert other.get(Evaluation, session_id) is not None
        other.rollback()
    db.expire_all()
    assert db.get(Evaluation, session_id) is None
    db.refresh(interview)
    assert (
        interview.status == SessionStatus.in_progress and interview.completed_at is None
    )
    turn = db.exec(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session_id)
        .order_by(col(InterviewTurn.turn_no))
    ).first()
    assert turn is not None and turn.answer_text == "Persisted evidence"


def test_job_lock_released_after_exception(db: Session) -> None:
    session_id, _, generation = completed(db)
    with pytest.raises(RuntimeError), evaluation_lock(engine, session_id):
        raise RuntimeError("worker aborted")
    run_evaluation(session_id, generation, RecordingAI())
    assert evaluation(db, session_id).status == EvaluationStatus.completed


def test_startup_lifespan_fails_abandoned_processing(db: Session) -> None:
    session_id, _, _ = completed(db)
    with TestClient(app):
        assert evaluation(db, session_id).status == EvaluationStatus.failed


def test_feedback_notes_unanswered_follow_up(db: Session) -> None:
    session_id, _, generation = completed(db, answered=2)
    turn = db.exec(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session_id)
        .order_by(col(InterviewTurn.turn_no))
    ).first()
    assert turn is not None
    db.add(
        InterviewTurn(
            session_id=session_id,
            question_id=turn.question_id,
            turn_no=3,
            question_text="Clarify the answer?",
            is_follow_up=True,
        )
    )
    db.commit()
    run_evaluation(session_id, generation, RecordingAI())
    result = evaluation(db, session_id)
    assert (
        result.feedback
        and "2/2" in result.feedback
        and "1 recorded turns unanswered" in result.feedback
    )
