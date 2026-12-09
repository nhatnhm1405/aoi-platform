"""Issue #24: real PostgreSQL locks and deterministic fake AI, no answer transport."""

import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.api.deps import get_ai_service
from app.core.config import settings
from app.core.db import engine
from app.core.errors import AppError
from app.main import app, expire_sessions
from app.models import (
    AnswerMode,
    Evaluation,
    InterviewSession,
    InterviewTurn,
    JobStatus,
    Question,
    QuestionStatus,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    User,
    get_datetime_utc,
)
from app.repositories.interview_flow import InterviewFlowRepository
from app.schemas.ai import TurnText
from app.services.ai.base import AIInvalidResponseError, AIUnavailableError
from app.services.ai.fake import FakeAIService
from app.services.interview_flow import InterviewFlowService
from tests.api.routes.test_candidate_access import linked_session
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for

URL = f"{settings.API_V1_STR}/candidate/session"


def configured(
    db: Session, count: int = 2
) -> tuple[InterviewSession, str, list[Question]]:
    session, token = linked_session(db, question_count=count)
    user = db.get(User, session.created_by)
    assert user is not None
    questions = [make_question(db, user) for _ in range(count)]
    for order, question in enumerate(questions, start=1):
        db.add(
            SessionQuestion(
                session_id=session.id,
                question_id=question.id,
                order_no=order,
                created_by=user.id,
            )
        )
    db.add(
        SessionCriterion(
            session_id=session.id,
            name="Knowledge",
            weight_percent=Decimal(100),
            created_by=user.id,
        )
    )
    db.commit()
    return session, token, questions


def start(client: TestClient, token: str):
    return client.post(f"{URL}/start", headers={"X-Session-Token": token})


def answer(
    token: str,
    turn_id: uuid.UUID | str,
    ai: FakeAIService | None = None,
    text: str = "  Answer  ",
):
    with Session(engine) as db:
        service = InterviewFlowService(
            InterviewFlowRepository(db), ai or FakeAIService()
        )
        return service.record_answer(
            token, uuid.UUID(str(turn_id)), text, AnswerMode.text
        )


def rows(db: Session, session_id: uuid.UUID) -> list[InterviewTurn]:
    db.expire_all()
    return list(
        db.exec(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session_id)
            .order_by(InterviewTurn.turn_no)
        ).all()
    )


@pytest.fixture(autouse=True)
def fake_ai():
    app.dependency_overrides[get_ai_service] = lambda: FakeAIService()
    yield
    app.dependency_overrides.pop(get_ai_service, None)


def test_start_contract_full_duration_and_config_lock(client: TestClient, db: Session):
    session, token, questions = configured(db)
    now = get_datetime_utc()
    session.available_until = now + timedelta(minutes=1)
    db.add(session)
    db.commit()
    response = start(client, token)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    db.refresh(session)
    assert session.status == SessionStatus.in_progress
    assert session.started_at is not None
    assert datetime.fromisoformat(body["ends_at"]) == session.started_at + timedelta(
        minutes=10
    )
    assert datetime.fromisoformat(body["ends_at"]) > session.available_until
    assert body["progress"] == {"answered_base": 0, "question_count": 2}
    assert body["question_text"] == questions[0].content
    assert (
        body["audio_url"]
        == f"{settings.API_V1_STR}/candidate/turns/{body['turn_id']}/audio"
    )
    assert body["turn_no"] == 1 and not body["is_follow_up"]
    assert 590 <= body["remaining_seconds"] <= 600
    assert "access_token_hash" not in body and "criteria" not in body
    user = db.get(User, session.created_by)
    assert user is not None
    response = client.patch(
        f"{settings.API_V1_STR}/sessions/{session.id}",
        headers=headers_for(user),
        json={"duration_minutes": 20},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_LOCKED"
    assert start(client, token).json()["detail"]["code"] == "SESSION_ALREADY_STARTED"
    assert len(rows(db, session.id)) == 1


@pytest.mark.parametrize("token", [None, "invalid", "x" * 129])
@pytest.mark.parametrize("path", ["start", "current-turn"])
def test_invalid_token(client: TestClient, token: str | None, path: str):
    headers = {"X-Session-Token": token} if token else {}
    response = client.request(
        "POST" if path == "start" else "GET", f"{URL}/{path}", headers=headers
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "INVALID_TOKEN"


@pytest.mark.parametrize(
    "state", [SessionStatus.cancelled, SessionStatus.completed, SessionStatus.expired]
)
def test_start_unavailable_status(
    client: TestClient, db: Session, state: SessionStatus
):
    session, token, _ = configured(db)
    session.status = state
    db.add(session)
    db.commit()
    response = start(client, token)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_NOT_AVAILABLE"
    assert rows(db, session.id) == []


@pytest.mark.parametrize(
    "problem",
    [
        "early",
        "expired",
        "archived",
        "deleted_question",
        "wrong_position",
        "count",
        "weights",
        "no_criteria",
        "order",
        "deleted_candidate",
        "deleted_session",
        "reissued",
        "draft",
    ],
)
def test_start_rechecks_conditions(client: TestClient, db: Session, problem: str):
    session, token, questions = configured(db)
    now = get_datetime_utc()
    expected = "SESSION_NOT_READY"
    if problem == "early":
        session.available_from = now + timedelta(hours=1)
        expected = "SESSION_NOT_AVAILABLE"
    elif problem == "expired":
        session.available_until = now - timedelta(seconds=1)
        expected = "SESSION_NOT_AVAILABLE"
    elif problem == "archived":
        questions[0].status = QuestionStatus.archived
    elif problem == "deleted_question":
        questions[0].deleted_at = now
    elif problem == "wrong_position":
        other, _ = linked_session(db)
        questions[0].job_position_id = (
            InterviewFlowRepository(db).candidate(other.candidate_id).job_position_id
        )
    elif problem == "count":
        session.question_count = 3
    elif problem in ("weights", "no_criteria"):
        criterion = db.exec(
            select(SessionCriterion).where(SessionCriterion.session_id == session.id)
        ).one()
        if problem == "weights":
            criterion.weight_percent = Decimal(90)
        else:
            criterion.deleted_at = now
        db.add(criterion)
    elif problem == "order":
        link = db.exec(
            select(SessionQuestion).where(
                SessionQuestion.session_id == session.id, SessionQuestion.order_no == 2
            )
        ).one()
        link.order_no = 3
        db.add(link)
    elif problem == "deleted_candidate":
        candidate = InterviewFlowRepository(db).candidate(session.candidate_id)
        candidate.deleted_at = now
        db.add(candidate)
        expected = "INVALID_TOKEN"
    elif problem == "deleted_session":
        session.deleted_at = now
        expected = "INVALID_TOKEN"
    elif problem == "reissued":
        session.access_token_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
        expected = "INVALID_TOKEN"
    elif problem == "draft":
        session.status = SessionStatus.draft
        expected = "INVALID_TOKEN"
    db.add(session)
    db.add(questions[0])
    db.commit()
    response = start(client, token)
    assert response.status_code == (401 if expected == "INVALID_TOKEN" else 409)
    assert response.json()["detail"]["code"] == expected
    db.refresh(session)
    assert session.started_at is None
    assert session.status != SessionStatus.in_progress
    assert rows(db, session.id) == []


def test_closed_position_still_allows_existing_session(client: TestClient, db: Session):
    session, token, _ = configured(db)
    repository = InterviewFlowRepository(db)
    position = repository.position(
        repository.candidate(session.candidate_id).job_position_id
    )
    position.status = JobStatus.closed
    db.add(position)
    db.commit()
    assert start(client, token).status_code == 200


def test_current_turn_is_stable_and_does_not_restart_clock(
    client: TestClient, db: Session
):
    session, token, _ = configured(db)
    first = start(client, token).json()
    for _ in range(2):
        response = client.get(f"{URL}/current-turn", headers={"X-Session-Token": token})
        assert response.status_code == 200
        assert response.json()["turn_id"] == first["turn_id"]
        assert response.json()["ends_at"] == first["ends_at"]
        assert response.headers["cache-control"] == "no-store"
    assert len(rows(db, session.id)) == 1


def test_answers_advance_to_question_count_and_enqueue_evaluation(
    client: TestClient, db: Session
):
    session, token, questions = configured(db)
    first = start(client, token).json()
    result = answer(token, first["turn_id"])
    assert result.answered_turn.answer_text == "Answer"
    assert result.answered_turn.answer_mode == AnswerMode.text
    assert result.next_turn is not None
    assert result.next_turn.question_text == questions[1].content
    assert result.next_turn.progress.answered_base == 1
    last = answer(token, result.next_turn.turn_id)
    assert last.session_state == "completed" and last.next_turn is None
    db.refresh(session)
    assert (
        session.status == SessionStatus.completed and session.completed_at is not None
    )
    assert len(rows(db, session.id)) == 2
    assert db.get(Evaluation, session.id) is not None  # #27 enqueues on completion.
    response = client.get(f"{URL}/current-turn", headers={"X-Session-Token": token})
    assert response.json()["detail"]["code"] == "SESSION_ENDED"


class AlwaysFollowUp(FakeAIService):
    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        return "Please explain further"


@pytest.mark.parametrize("limit", [0, 1, 2])
def test_follow_up_limit_per_base(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch, limit: int
):
    monkeypatch.setattr(settings, "INTERVIEW_MAX_FOLLOW_UPS", limit)
    session, token, questions = configured(db)
    turn_id = start(client, token).json()["turn_id"]
    result = None
    for _ in range(2 * (limit + 1)):
        result = answer(token, turn_id, AlwaysFollowUp())
        if result.next_turn is None:
            break
        turn_id = result.next_turn.turn_id
    assert result is not None and result.session_state == "completed"
    turns = rows(db, session.id)
    assert len(turns) == 2 * (limit + 1)
    for question in questions:
        group = [t for t in turns if t.question_id == question.id]
        assert len(group) == limit + 1 and not group[0].is_follow_up
        assert all(t.is_follow_up for t in group[1:])


class BrokenFollowUp(FakeAIService):
    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        raise AIUnavailableError("offline failure")

    def rephrase_question(self, question: str) -> str:
        raise AssertionError("Fallback must use the next base question verbatim")


def test_follow_up_failure_uses_next_base_verbatim(client: TestClient, db: Session):
    session, token, questions = configured(db)
    first = start(client, token).json()
    result = answer(token, first["turn_id"], BrokenFollowUp())
    assert result.next_turn is not None
    assert result.next_turn.question_text == questions[1].content
    assert not result.next_turn.is_follow_up
    final = answer(token, result.next_turn.turn_id, BrokenFollowUp())
    assert final.session_state == "completed"
    assert all(t.answered_at is not None for t in rows(db, session.id))


class BrokenRephrase(FakeAIService):
    def rephrase_question(self, question: str) -> str:
        raise AIInvalidResponseError("bad AI response")


def test_rephrase_failure_uses_base_question(client: TestClient, db: Session):
    _, token, questions = configured(db)
    app.dependency_overrides[get_ai_service] = lambda: BrokenRephrase()
    first = start(client, token).json()
    assert first["question_text"] == questions[0].content
    result = answer(token, first["turn_id"], BrokenRephrase())
    assert (
        result.next_turn is not None
        and result.next_turn.question_text == questions[1].content
    )


def test_duplicate_and_foreign_answers(client: TestClient, db: Session):
    _, token, _ = configured(db)
    first = start(client, token).json()
    answer(token, first["turn_id"])
    with pytest.raises(AppError) as error:
        answer(token, first["turn_id"])
    assert error.value.detail["code"] == "TURN_ALREADY_ANSWERED"
    with pytest.raises(AppError) as error:
        answer(token, uuid.uuid4())
    assert error.value.status_code == 404


@pytest.mark.parametrize("offset", [-1, 0, 1, 30, 31])
def test_answer_deadline_boundary(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch, offset: int
):
    session, token, _ = configured(db)
    first = start(client, token).json()
    fixed_end = datetime(2030, 1, 1, tzinfo=UTC)
    session.started_at = fixed_end - timedelta(minutes=session.duration_minutes)
    db.add(session)
    db.commit()
    now = fixed_end + timedelta(seconds=offset)
    monkeypatch.setattr("app.services.interview_flow.get_datetime_utc", lambda: now)
    if offset > settings.ANSWER_GRACE_SECONDS:
        with pytest.raises(AppError) as error:
            answer(token, first["turn_id"])
        assert error.value.detail["code"] == "SESSION_ENDED"
        assert rows(db, session.id)[0].answered_at is None
    else:
        result = answer(token, first["turn_id"])
        assert (result.next_turn is not None) == (offset < 0)
        assert result.session_state == ("in_progress" if offset < 0 else "completed")
        assert rows(db, session.id)[0].answered_at == now
    db.refresh(session)
    if offset >= 0:
        assert session.completed_at == fixed_end


def test_ai_latency_cannot_open_next_turn_after_deadline(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
):
    session, token, _ = configured(db)
    first = start(client, token).json()
    fixed_end = datetime(2030, 1, 1, tzinfo=UTC)
    session.started_at = fixed_end - timedelta(minutes=session.duration_minutes)
    db.add(session)
    db.commit()
    clock = [fixed_end - timedelta(seconds=1)]
    monkeypatch.setattr(
        "app.services.interview_flow.get_datetime_utc", lambda: clock[0]
    )

    class SlowAI(FakeAIService):
        def decide_follow_up(
            self, base_question: str, turns: list[TurnText]
        ) -> str | None:
            clock[0] = fixed_end + timedelta(seconds=2)
            return "Too late"

    result = answer(token, first["turn_id"], SlowAI())
    assert result.session_state == "completed" and result.next_turn is None
    assert len(rows(db, session.id)) == 1
    db.refresh(session)
    assert session.completed_at == fixed_end


@pytest.mark.parametrize("reader", ["candidate", "current", "detail", "list", "sweep"])
def test_overdue_session_really_completes_on_read_or_sweep(
    client: TestClient, db: Session, reader: str
):
    session, token, _ = configured(db)
    start(client, token)
    session.started_at = get_datetime_utc() - timedelta(
        minutes=10, seconds=settings.ANSWER_GRACE_SECONDS + 5
    )
    db.add(session)
    db.commit()
    expected_end = session.started_at + timedelta(minutes=10)
    if reader == "sweep":
        expire_sessions()
        expire_sessions()  # Repeated sweep does not change completion time.
    elif reader in ("candidate", "current"):
        suffix = "/current-turn" if reader == "current" else ""
        response = client.get(URL + suffix, headers={"X-Session-Token": token})
        assert response.status_code == (409 if reader == "current" else 200)
    else:
        user = db.get(User, session.created_by)
        assert user is not None
        suffix = f"/{session.id}" if reader == "detail" else ""
        response = client.get(
            f"{settings.API_V1_STR}/sessions{suffix}", headers=headers_for(user)
        )
        assert response.status_code == 200
    db.refresh(session)
    assert session.status == SessionStatus.completed
    assert session.completed_at == expected_end
    assert db.get(Evaluation, session.id) is None


def test_two_concurrent_starts_create_one_turn(client: TestClient, db: Session):
    session, token, _ = configured(db)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(start, client, token) for _ in range(2)]
        responses = [future.result(timeout=15) for future in futures]
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert len(rows(db, session.id)) == 1


def test_two_concurrent_answers_create_one_next_turn(client: TestClient, db: Session):
    session, token, _ = configured(db)
    first = start(client, token).json()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(answer, token, first["turn_id"]) for _ in range(2)]
        results = []
        for future in futures:
            try:
                results.append(future.result(timeout=15))
            except AppError as error:
                assert error.detail["code"] == "TURN_ALREADY_ANSWERED"
    assert len(results) == 1
    assert len(rows(db, session.id)) == 2


@pytest.mark.parametrize("text", [" ", "x" * 5001])
def test_invalid_text_does_not_store_an_answer(
    client: TestClient, db: Session, text: str
):
    session, token, _ = configured(db)
    first = start(client, token).json()
    with pytest.raises(ValueError):
        answer(token, first["turn_id"], text=text)
    assert rows(db, session.id)[0].answered_at is None


def test_pretranscribed_voice_keeps_answer_mode(client: TestClient, db: Session):
    session, token, _ = configured(db)
    first = start(client, token).json()
    with Session(engine) as connection:
        service = InterviewFlowService(
            InterviewFlowRepository(connection), FakeAIService()
        )
        result = service.record_answer(
            token, uuid.UUID(first["turn_id"]), "voice transcript", AnswerMode.voice
        )
    assert result.answered_turn.answer_mode == AnswerMode.voice
    assert rows(db, session.id)[0].answer_mode == AnswerMode.voice


@pytest.mark.parametrize("state", [SessionStatus.open, SessionStatus.completed])
def test_current_turn_rejects_non_running_session(
    client: TestClient, db: Session, state: SessionStatus
):
    session, token, _ = configured(db)
    session.status = state
    db.add(session)
    db.commit()
    response = client.get(f"{URL}/current-turn", headers={"X-Session-Token": token})
    assert response.status_code == 409
    expected = (
        "SESSION_ENDED" if state == SessionStatus.completed else "SESSION_NOT_AVAILABLE"
    )
    assert response.json()["detail"]["code"] == expected


def test_stale_turn_is_rejected(client: TestClient, db: Session):
    session, token, _ = configured(db)
    first = start(client, token).json()
    # A stale unanswered turn must not supersede the latest checkpoint.
    previous = rows(db, session.id)[0]
    extra = InterviewTurn(
        session_id=session.id,
        turn_no=2,
        question_id=previous.question_id,
        is_follow_up=True,
        question_text="Current question",
    )
    db.add(extra)
    db.commit()
    with pytest.raises(AppError) as error:
        answer(token, first["turn_id"])
    assert error.value.detail["code"] == "TURN_NOT_CURRENT"
    assert all(t.answered_at is None for t in rows(db, session.id))


def test_start_revalidates_token_after_waiting_for_lock(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
):
    session, token, _ = configured(db)
    found = Event()
    original = InterviewFlowRepository.by_token_hash

    def signal_found(repository: InterviewFlowRepository, token_hash: str):
        result = original(repository, token_hash)
        found.set()
        return result

    monkeypatch.setattr(InterviewFlowRepository, "by_token_hash", signal_found)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with Session(engine) as hr_connection:
            # Reissuing uses the session lock. The candidate request has already
            # found the old hash but must refresh it after this lock is released.
            locked = InterviewFlowRepository(hr_connection).get(session.id, lock=True)
            assert locked is not None
            future = pool.submit(start, client, token)
            assert found.wait(timeout=5)
            locked.access_token_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
            hr_connection.add(locked)
            hr_connection.commit()
        response = future.result(timeout=10)
    assert response.status_code == 401
    assert rows(db, session.id) == []


def test_start_rechecks_window_after_configuration_locks(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
):
    session, token, _ = configured(db)
    now = get_datetime_utc()
    session.available_until = now + timedelta(seconds=1)
    db.add(session)
    db.commit()
    clock = [now]
    monkeypatch.setattr(
        "app.services.interview_flow.get_datetime_utc", lambda: clock[0]
    )
    original = InterviewFlowRepository.lock_questions

    def after_wait(repository: InterviewFlowRepository, ids: list[uuid.UUID]):
        result = original(repository, ids)
        clock[0] = now + timedelta(seconds=2)
        return result

    monkeypatch.setattr(InterviewFlowRepository, "lock_questions", after_wait)
    response = start(client, token)
    assert response.status_code == 409
    db.refresh(session)
    assert session.status == SessionStatus.expired
    assert session.started_at is None and rows(db, session.id) == []


def test_sweep_racing_slow_answer_preserves_transcript(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
):
    session, token, _ = configured(db)
    first = start(client, token).json()
    fixed_end = datetime(2030, 1, 1, tzinfo=UTC)
    session.started_at = fixed_end - timedelta(minutes=session.duration_minutes)
    db.add(session)
    db.commit()
    clock = [fixed_end - timedelta(seconds=1)]
    entered = Event()
    release = Event()
    monkeypatch.setattr(
        "app.services.interview_flow.get_datetime_utc", lambda: clock[0]
    )
    monkeypatch.setattr(
        "app.main.get_datetime_utc", lambda: fixed_end + timedelta(seconds=31)
    )

    class WaitingAI(FakeAIService):
        def decide_follow_up(
            self, base_question: str, turns: list[TurnText]
        ) -> str | None:
            entered.set()
            assert release.wait(timeout=5)
            return "Too late"

    with ThreadPoolExecutor(max_workers=2) as pool:
        submitted = pool.submit(answer, token, first["turn_id"], WaitingAI())
        assert entered.wait(timeout=5)
        sweep = pool.submit(expire_sessions)
        clock[0] = fixed_end + timedelta(seconds=31)
        release.set()
        result = submitted.result(timeout=10)
        sweep.result(timeout=10)
    assert result.session_state == "completed"
    stored = rows(db, session.id)
    assert len(stored) == 1 and stored[0].answer_text == "Answer"
    assert stored[0].answered_at == fixed_end - timedelta(seconds=1)
    db.refresh(session)
    assert session.completed_at == fixed_end
