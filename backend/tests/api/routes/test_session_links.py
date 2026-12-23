import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import timedelta
from decimal import Decimal
from threading import Event
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.db import engine
from app.core.errors import AppError
from app.main import expire_sessions
from app.models import (
    Candidate,
    InterviewSession,
    Question,
    QuestionStatus,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    User,
    UserRole,
    get_datetime_utc,
)
from app.repositories.candidate import CandidateRepository
from app.repositories.interview_session import InterviewSessionRepository
from app.repositories.job_position import JobPositionRepository
from app.services.candidate import CandidateService
from app.services.interview_flow import InterviewFlowService
from app.services.interview_session import InterviewSessionService
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session


@pytest.mark.parametrize(
    "problem", ["count", "weight", "past", "archived", "deleted_candidate"]
)
def test_open_rejects_changed_conditions(
    client: TestClient, db: Session, problem: str
) -> None:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate)
    question = make_question(db, hr)
    headers = headers_for(hr)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    assert (
        client.put(
            f"{url}/questions",
            headers=headers,
            json={"question_ids": [str(question.id)]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"{url}/criteria",
            headers=headers,
            json={
                "items": [
                    {
                        "name": "Skill",
                        "weight_percent": 50 if problem == "weight" else 100,
                    }
                ]
            },
        ).status_code
        == 200
    )
    db.expire_all()
    if problem == "count":
        interview.question_count = 2
    elif problem == "past":
        interview.available_until = get_datetime_utc() - timedelta(seconds=1)
    elif problem == "archived":
        question.status = QuestionStatus.archived
        db.add(question)
    elif problem == "deleted_candidate":
        candidate.deleted_at = get_datetime_utc()
        db.add(candidate)
    db.add(interview)
    db.commit()
    response = client.post(f"{url}/open", headers=headers)
    assert response.status_code == (404 if problem == "deleted_candidate" else 409)
    db.expire_all()
    assert (
        interview.status == SessionStatus.draft and interview.access_token_hash is None
    )


def test_open_and_reissue_link(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    admin = make_user(db, UserRole.admin)
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate)
    question = make_question(db, hr)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    headers = headers_for(hr)
    assert client.post(f"{url}/open", headers=headers_for(admin)).status_code == 403
    response = client.post(f"{url}/open", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_NOT_READY"
    assert len(response.json()["detail"]["errors"]) >= 2
    assert (
        client.put(
            f"{url}/questions",
            headers=headers,
            json={"question_ids": [str(question.id)]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"{url}/criteria",
            headers=headers,
            json={"items": [{"name": "Skill", "weight_percent": 100}]},
        ).status_code
        == 200
    )
    response = client.post(f"{url}/open", headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["session"]["status"] == "open"
    token = urlsplit(body["join_url"]).path.rsplit("/", 1)[-1]
    db.expire_all()
    row = db.get(InterviewSession, interview.id)
    assert (
        row is not None
        and row.access_token_hash == hashlib.sha256(token.encode()).hexdigest()
    )
    assert client.post(f"{url}/open", headers=headers).status_code == 409
    second = client.post(f"{url}/link", headers=headers)
    assert second.status_code == 200
    new_token = urlsplit(second.json()["join_url"]).path.rsplit("/", 1)[-1]
    assert token != new_token
    db.expire_all()
    assert row.access_token_hash == hashlib.sha256(new_token.encode()).hexdigest()
    assert "access_token_hash" not in client.get(url, headers=headers).json()


def test_expiry_sweep_and_read(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate, status=SessionStatus.open)
    interview.available_until = get_datetime_utc() - timedelta(seconds=1)
    db.add(interview)
    db.commit()
    expire_sessions()
    db.expire_all()
    assert interview.status == SessionStatus.expired
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    assert client.get(url, headers=headers_for(hr)).json()["status"] == "expired"
    assert client.post(f"{url}/link", headers=headers_for(hr)).status_code == 409


def test_simultaneous_open_only_issues_one_link(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate)
    question = make_question(db, hr)
    headers = headers_for(hr)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    assert (
        client.put(
            f"{url}/questions",
            headers=headers,
            json={"question_ids": [str(question.id)]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"{url}/criteria",
            headers=headers,
            json={"items": [{"name": "Skill", "weight_percent": 100}]},
        ).status_code
        == 200
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda _: client.post(f"{url}/open", headers=headers), range(2)
            )
        )
    assert sorted(response.status_code for response in results) == [200, 409]


def service(db: Session) -> InterviewSessionService:
    return InterviewSessionService(
        InterviewSessionRepository(db),
        CandidateRepository(db),
        JobPositionRepository(db),
    )


def make_ready_session(
    db: Session, hr: User
) -> tuple[Candidate, InterviewSession, Question]:
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate)
    question = make_question(db, hr)
    db.add(
        SessionQuestion(
            session_id=interview.id,
            question_id=question.id,
            order_no=1,
            created_by=hr.id,
        )
    )
    db.add(
        SessionCriterion(
            session_id=interview.id,
            name="Skill",
            weight_percent=Decimal(100),
            created_by=hr.id,
        )
    )
    db.commit()
    return candidate, interview, question


def make_overdue_open_session(db: Session, hr: User) -> InterviewSession:
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate, status=SessionStatus.open)
    interview.available_until = get_datetime_utc() - timedelta(seconds=1)
    interview.access_token_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
    db.add(interview)
    db.commit()
    return interview


def test_reading_an_overdue_session_expires_it(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_overdue_open_session(db, hr)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    response = client.get(url, headers=headers_for(hr))
    assert response.status_code == 200
    assert response.json()["status"] == "expired"
    db.expire_all()
    assert interview.status == SessionStatus.expired


def test_writing_an_overdue_session_reports_locked(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_overdue_open_session(db, hr)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}"
    response = client.patch(url, headers=headers_for(hr), json={"question_count": 1})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_LOCKED"
    db.expire_all()
    assert interview.status == SessionStatus.expired


def test_reissuing_an_overdue_link_expires_the_session(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    interview = make_overdue_open_session(db, hr)
    old_hash = interview.access_token_hash
    url = f"{settings.API_V1_STR}/sessions/{interview.id}/link"
    response = client.post(url, headers=headers_for(hr))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "INVALID_STATUS"
    db.expire_all()
    assert interview.status == SessionStatus.expired
    assert interview.access_token_hash == old_hash


def test_admin_cannot_reissue_link(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    admin = make_user(db, UserRole.admin)
    candidate = make_candidate(db, hr, make_position(db, hr))
    interview = make_session(db, candidate, status=SessionStatus.open)
    url = f"{settings.API_V1_STR}/sessions/{interview.id}/link"
    response = client.post(url, headers=headers_for(admin))
    assert response.status_code == 403
    db.expire_all()
    assert interview.access_token_hash is None


def run_open(session_id: uuid.UUID, user_id: uuid.UUID, ready: Event) -> str:
    with Session(engine) as connection:
        # Keep a stale row in the identity map: the locks must refresh it.
        assert connection.get(InterviewSession, session_id) is not None
        ready.set()
        try:
            service(connection).open_session(session_id, user_id)
            return "opened"
        except AppError as error:
            assert isinstance(error.detail, dict)
            return str(error.detail["code"])


@pytest.mark.parametrize("change", ["archive", "move"])
def test_open_waits_for_question_change(db: Session, change: str) -> None:
    hr = make_user(db, UserRole.hr)
    _, interview, question = make_ready_session(db, hr)
    other = make_position(db, hr)
    session_id, question_id, user_id, other_id = (
        interview.id,
        question.id,
        hr.id,
        other.id,
    )
    ready = Event()
    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        row = writer.exec(
            select(Question).where(Question.id == question_id).with_for_update()
        ).one()
        future = executor.submit(run_open, session_id, user_id, ready)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            if change == "archive":
                row.status = QuestionStatus.archived
            else:
                row.job_position_id = other_id
            writer.add(row)
            writer.commit()
            assert future.result(timeout=5) == "SESSION_NOT_READY"
        finally:
            writer.rollback()
    db.expire_all()
    assert interview.status == SessionStatus.draft
    assert interview.access_token_hash is None


def test_open_waits_for_candidate_deletion(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    candidate, interview, _ = make_ready_session(db, hr)
    session_id, candidate_id, user_id = interview.id, candidate.id, hr.id
    ready = Event()
    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        row = CandidateRepository(writer).get(candidate_id, lock=True)
        assert row is not None
        future = executor.submit(run_open, session_id, user_id, ready)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            row.deleted_at = get_datetime_utc()
            writer.add(row)
            writer.commit()
            assert future.result(timeout=5) == "NOT_FOUND"
        finally:
            writer.rollback()
    db.expire_all()
    assert interview.status == SessionStatus.draft
    assert interview.access_token_hash is None


def test_candidate_deletion_waits_for_open(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    candidate, interview, _ = make_ready_session(db, hr)
    session_id, candidate_id, user_id = interview.id, candidate.id, hr.id
    ready = Event()

    class UncommittedRepository(InterviewSessionRepository):
        def commit(self) -> None:
            self.flush()

    def delete() -> str:
        with Session(engine) as connection:
            ready.set()
            try:
                CandidateService(
                    CandidateRepository(connection), JobPositionRepository(connection)
                ).delete(candidate_id, user_id)
                return "deleted"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        InterviewSessionService(
            UncommittedRepository(writer),
            CandidateRepository(writer),
            JobPositionRepository(writer),
        ).open_session(session_id, user_id)
        future = executor.submit(delete)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            writer.commit()
            assert future.result(timeout=5) == "CANDIDATE_HAS_ACTIVE_SESSION"
        finally:
            writer.rollback()
    db.expire_all()
    assert candidate.deleted_at is None


def test_open_edits_validate_the_replacement_and_keep_the_link(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    _, session, question = make_ready_session(db, hr)
    url = f"{settings.API_V1_STR}/sessions/{session.id}"
    headers = headers_for(hr)
    opened = client.post(url + "/open", headers=headers).json()
    token = urlsplit(opened["join_url"]).path.split("/")[-1]
    original = opened["session"]
    past = (get_datetime_utc() - timedelta(hours=1)).isoformat()
    for method, suffix, body, errors in [
        (
            "patch",
            "",
            {"question_count": 2, "available_until": past},
            [
                "Question count exceeds selected questions",
                "Availability window has ended",
            ],
        ),
        (
            "put",
            "/questions",
            {"question_ids": []},
            [
                "At least one question is required",
                "Question count exceeds selected questions",
            ],
        ),
    ]:
        response = client.request(method, url + suffix, headers=headers, json=body)
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert detail["code"] == "SESSION_NOT_READY" and detail["errors"] == errors
        assert client.get(url, headers=headers).json() == original

    question.status = QuestionStatus.archived
    db.add(question)
    db.commit()
    bad_weights = client.put(
        url + "/criteria",
        headers=headers,
        json={"items": [{"name": "New", "weight_percent": 99}]},
    )
    assert bad_weights.status_code == 409
    assert bad_weights.json()["detail"]["code"] == "WEIGHT_TOTAL_INVALID"
    assert client.get(url, headers=headers).json() == original
    for method, suffix, payload in [
        ("patch", "", {"duration_minutes": 20}),
        ("put", "/criteria", {"items": [{"name": "New", "weight_percent": 100}]}),
    ]:
        failed = client.request(method, url + suffix, headers=headers, json=payload)
        assert failed.status_code == 409
        assert failed.json()["detail"]["code"] == "SESSION_NOT_READY"
        assert failed.json()["detail"]["errors"] == [
            "Selected questions are no longer available"
        ]
    replacement = make_question(db, hr)
    assert (
        client.put(
            url + "/questions",
            headers=headers,
            json={"question_ids": [str(replacement.id)]},
        ).status_code
        == 200
    )
    assert (
        client.patch(url, headers=headers, json={"duration_minutes": 20}).status_code
        == 200
    )
    assert (
        client.put(
            url + "/criteria",
            headers=headers,
            json={"items": [{"name": "New", "weight_percent": 100}]},
        ).status_code
        == 200
    )
    access = client.get(
        f"{settings.API_V1_STR}/candidate/session", headers={"X-Session-Token": token}
    )
    assert access.json()["access_state"] == "ready"


@pytest.mark.parametrize("problem", ["archived", "missing"])
def test_open_rejects_unusable_question_ids(
    client: TestClient, db: Session, problem: str
) -> None:
    hr = make_user(db, UserRole.hr)
    _, session, selected = make_ready_session(db, hr)
    headers = headers_for(hr)
    url = f"{settings.API_V1_STR}/sessions/{session.id}"
    opened = client.post(url + "/open", headers=headers)
    assert opened.status_code == 200
    invalid_id = uuid.uuid4()
    if problem == "archived":
        archived = make_question(db, hr)
        archived.status = QuestionStatus.archived
        db.add(archived)
        db.commit()
        invalid_id = archived.id
    response = client.put(
        url + "/questions",
        headers=headers,
        json={"question_ids": [str(selected.id), str(invalid_id)]},
    )
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "QUESTION_NOT_USABLE"
    assert detail["errors"] == [str(invalid_id)]
    assert client.get(url, headers=headers).json() == opened.json()["session"]


@pytest.mark.parametrize("opened", [False, True])
def test_cancel_session(client: TestClient, db: Session, opened: bool) -> None:
    hr = make_user(db, UserRole.hr)
    _, session, _ = make_ready_session(db, hr)
    url = f"{settings.API_V1_STR}/sessions/{session.id}"
    headers = headers_for(hr)
    if opened:
        link = client.post(url + "/open", headers=headers).json()["join_url"]
        token = urlsplit(link).path.split("/")[-1]
    response = client.post(url + "/cancel", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    db.refresh(session)
    assert session.updated_by == hr.id
    assert (session.access_token_hash is not None) == opened
    assert (
        client.post(url + "/cancel", headers=headers).json()["detail"]["code"]
        == "SESSION_LOCKED"
    )
    assert client.post(url + "/link", headers=headers).status_code == 409
    if opened:
        candidate_url = f"{settings.API_V1_STR}/candidate/session"
        auth = {"X-Session-Token": token}
        assert (
            client.get(candidate_url, headers=auth).json()["access_state"]
            == "cancelled"
        )
        assert client.post(candidate_url + "/start", headers=auth).status_code == 409
        assert (
            client.get(candidate_url + "/current-turn", headers=auth).status_code == 409
        )
        turn_url = f"{settings.API_V1_STR}/candidate/turns/{uuid.uuid4()}"
        # No turns exist before Start. Audio for an unknown turn returns 404.
        assert client.get(turn_url + "/audio", headers=auth).status_code == 404
        assert (
            client.post(
                turn_url + "/answer/text", headers=auth, json={"text": "Example"}
            ).status_code
            == 409
        )


def test_cancel_while_start_waits_for_session_lock(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    _, session, _ = make_ready_session(db, hr)
    token = service(db).open_session(session.id, hr.id).join_url.split("/")[-1]
    with ThreadPoolExecutor(max_workers=1) as pool:
        with Session(engine) as writer:
            assert InterviewSessionRepository(writer).get(session.id, lock=True)
            starting = pool.submit(
                client.post,
                f"{settings.API_V1_STR}/candidate/session/start",
                headers={"X-Session-Token": token},
            )
            with pytest.raises(TimeoutError):
                starting.result(timeout=0.2)
            service(writer).cancel_session(session.id, hr.id)
        response = starting.result(timeout=10)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_NOT_AVAILABLE"
    db.refresh(session)
    assert session.status == SessionStatus.cancelled and session.started_at is None


@pytest.mark.parametrize("action", ["cancel", "edit"])
def test_hr_write_waiting_for_start_is_locked(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    hr = make_user(db, UserRole.hr)
    _, session, _ = make_ready_session(db, hr)
    token = service(db).open_session(session.id, hr.id).join_url.split("/")[-1]
    headers = headers_for(hr)
    url = f"{settings.API_V1_STR}/sessions/{session.id}"
    entered, release = Event(), Event()
    original = InterviewFlowService._rephrase

    def pause(service: InterviewFlowService, question: Question) -> str:
        entered.set()
        assert release.wait(timeout=10)
        return original(service, question)

    monkeypatch.setattr(InterviewFlowService, "_rephrase", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        starting = pool.submit(
            client.post,
            f"{settings.API_V1_STR}/candidate/session/start",
            headers={"X-Session-Token": token},
        )
        assert entered.wait(timeout=5)
        try:
            if action == "cancel":
                writing = pool.submit(client.post, url + "/cancel", headers=headers)
            else:
                writing = pool.submit(
                    client.patch, url, headers=headers, json={"duration_minutes": 60}
                )
            with pytest.raises(TimeoutError):
                writing.result(timeout=0.2)
        finally:
            release.set()
        assert starting.result(timeout=10).status_code == 200
        response = writing.result(timeout=10)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SESSION_LOCKED"
    db.refresh(session)
    assert (
        session.status == SessionStatus.in_progress and session.duration_minutes == 10
    )
