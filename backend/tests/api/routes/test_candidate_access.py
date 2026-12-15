import hashlib
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import (
    AnswerMode,
    Candidate,
    HrDecision,
    InterviewSession,
    InterviewTurn,
    SessionStatus,
    UserRole,
    get_datetime_utc,
)
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/candidate/session"

CONFIRMATION_KEYS = {
    "candidate",
    "job_position",
    "duration_minutes",
    "question_count",
    "require_camera",
}


def linked_session(
    db: Session,
    *,
    status: SessionStatus = SessionStatus.open,
    **changes: Any,
) -> tuple[InterviewSession, str]:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    session = make_session(db, candidate, status=status)
    token = secrets.token_urlsafe(32)
    session.access_token_hash = hashlib.sha256(token.encode()).hexdigest()
    for key, value in changes.items():
        setattr(session, key, value)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, token


def session_candidate(db: Session, session: InterviewSession) -> Candidate:
    candidate = db.get(Candidate, session.candidate_id)
    assert candidate is not None
    return candidate


def get(client: TestClient, token: str | None) -> Any:
    headers = {} if token is None else {"X-Session-Token": token}
    return client.get(URL, headers=headers)


def present(body: dict[str, Any]) -> set[str]:
    return {key for key, value in body.items() if value is not None}


def assert_invalid(response: Any) -> None:
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "INVALID_TOKEN"


@pytest.mark.parametrize("token", [None, "", "not-a-token", "x" * 129])
def test_rejects_missing_or_unknown_token(
    client: TestClient, token: str | None
) -> None:
    assert_invalid(get(client, token))


def test_jwt_does_not_grant_candidate_access(client: TestClient, db: Session) -> None:
    headers = headers_for(make_user(db, UserRole.hr))
    assert_invalid(client.get(URL, headers=headers))


@pytest.mark.parametrize("problem", ["draft", "deleted_session", "deleted_candidate"])
def test_rejects_links_that_no_longer_grant_access(
    client: TestClient, db: Session, problem: str
) -> None:
    session, token = linked_session(
        db,
        status=SessionStatus.draft if problem == "draft" else SessionStatus.open,
        deleted_at=get_datetime_utc() if problem == "deleted_session" else None,
    )
    if problem == "deleted_candidate":
        candidate = session_candidate(db, session)
        candidate.deleted_at = get_datetime_utc()
        db.add(candidate)
        db.commit()
    assert_invalid(get(client, token))


def test_ready_returns_only_confirmation_info(client: TestClient, db: Session) -> None:
    session, token = linked_session(
        db,
        available_from=get_datetime_utc() - timedelta(minutes=1),
        available_until=get_datetime_utc() + timedelta(hours=1),
        require_camera=True,
        hr_note="internal",
    )
    candidate = session_candidate(db, session)
    response = get(client, token)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert body["access_state"] == "ready"
    assert present(body) == {"access_state", "server_time"} | CONFIRMATION_KEYS
    assert body["candidate"] == {
        "full_name": candidate.full_name,
        "email": candidate.email,
    }
    assert set(body["job_position"]) == {"title"}
    assert body["duration_minutes"] == 10
    assert body["question_count"] == 1
    assert body["require_camera"] is True
    text = response.text
    for secret in (
        str(session.id),
        str(candidate.id),
        str(candidate.job_position_id),
        session.access_token_hash or "",
        "internal",
        "hr_decision",
        "evaluation",
    ):
        assert secret not in text


def test_not_yet_open_shows_the_window_only(client: TestClient, db: Session) -> None:
    starts = get_datetime_utc() + timedelta(hours=1)
    _, token = linked_session(
        db, available_from=starts, available_until=starts + timedelta(hours=1)
    )
    body = get(client, token).json()
    assert body["access_state"] == "not_yet_open"
    assert present(body) == {
        "access_state",
        "server_time",
        "available_from",
        "available_until",
    }


def test_overdue_open_session_expires_on_read(client: TestClient, db: Session) -> None:
    session, token = linked_session(
        db, available_until=get_datetime_utc() - timedelta(seconds=1)
    )
    body = get(client, token).json()
    assert body["access_state"] == "expired"
    assert present(body) == {"access_state", "server_time"}
    db.expire_all()
    assert session.status == SessionStatus.expired
    assert session.updated_by is None
    # Reading again keeps the same answer without a second update.
    assert get(client, token).json()["access_state"] == "expired"


@pytest.mark.parametrize(
    ("status", "state"),
    [(SessionStatus.expired, "expired"), (SessionStatus.cancelled, "cancelled")],
)
def test_closed_sessions_return_no_details(
    client: TestClient, db: Session, status: SessionStatus, state: str
) -> None:
    _, token = linked_session(db, status=status)
    body = get(client, token).json()
    assert body["access_state"] == state
    assert present(body) == {"access_state", "server_time"}


def add_turns(db: Session, session: InterviewSession) -> None:
    hr = make_user(db, UserRole.hr)
    question = make_question(db, hr)
    now = get_datetime_utc()
    # (follow-up, answered, deleted): only the first counts as answered base.
    for turn_no, (follow_up, answered, deleted) in enumerate(
        [
            (False, True, False),
            (True, True, False),
            (False, True, True),
            (False, False, False),
        ],
        start=1,
    ):
        db.add(
            InterviewTurn(
                session_id=session.id,
                turn_no=turn_no,
                question_id=question.id,
                question_text=question.content,
                is_follow_up=follow_up,
                answered_at=now if answered else None,
                answer_text="a" if answered else None,
                answer_mode=AnswerMode.text if answered else None,
                deleted_at=now if deleted else None,
            )
        )
    db.commit()


def test_completed_shows_progress_only(client: TestClient, db: Session) -> None:
    session, token = linked_session(
        db,
        status=SessionStatus.completed,
        question_count=3,
        started_at=get_datetime_utc() - timedelta(minutes=5),
        completed_at=get_datetime_utc(),
    )
    session.hr_decision = HrDecision.pass_
    session.decided_by = session.created_by
    session.decided_at = get_datetime_utc()
    db.add(session)
    db.commit()
    add_turns(db, session)
    response = get(client, token)
    body = response.json()
    assert body["access_state"] == "completed"
    assert present(body) == {"access_state", "server_time", "progress"}
    # Only answered, non-deleted base questions count.
    assert body["progress"] == {"answered_base": 1, "question_count": 3}
    assert "pass" not in response.text


def test_in_progress_returns_timing_and_progress(
    client: TestClient, db: Session
) -> None:
    started = get_datetime_utc() - timedelta(minutes=4)
    session, token = linked_session(
        db, status=SessionStatus.in_progress, question_count=2, started_at=started
    )
    add_turns(db, session)
    body = get(client, token).json()
    assert body["access_state"] == "in_progress"
    assert (
        present(body)
        == {
            "access_state",
            "server_time",
            "started_at",
            "ends_at",
            "remaining_seconds",
            "progress",
        }
        | CONFIRMATION_KEYS
    )
    assert 5 * 60 <= body["remaining_seconds"] <= 6 * 60
    assert body["progress"] == {"answered_base": 1, "question_count": 2}


def test_in_progress_within_grace_has_zero_remaining(
    client: TestClient, db: Session
) -> None:
    started = get_datetime_utc() - timedelta(minutes=10, seconds=5)
    _, token = linked_session(db, status=SessionStatus.in_progress, started_at=started)
    body = get(client, token).json()
    assert body["access_state"] == "in_progress"
    assert body["remaining_seconds"] == 0


def test_in_progress_past_grace_reads_as_completed(
    client: TestClient, db: Session
) -> None:
    started = get_datetime_utc() - timedelta(
        minutes=10, seconds=settings.ANSWER_GRACE_SECONDS + 5
    )
    session, token = linked_session(
        db, status=SessionStatus.in_progress, started_at=started
    )
    body = get(client, token).json()
    assert body["access_state"] == "completed"
    assert present(body) == {"access_state", "server_time", "progress"}
    # Interview flow #24 now persists completion during the late check.
    db.expire_all()
    assert session.status == SessionStatus.completed


def test_reissued_link_replaces_the_old_one(client: TestClient, db: Session) -> None:
    session, old_token = linked_session(db)
    assert get(client, old_token).json()["access_state"] == "ready"
    hr = make_user(db, UserRole.hr)
    response = client.post(
        f"{settings.API_V1_STR}/sessions/{session.id}/link", headers=headers_for(hr)
    )
    assert response.status_code == 200
    new_token = urlsplit(response.json()["join_url"]).path.rsplit("/", 1)[-1]
    assert_invalid(get(client, old_token))
    assert get(client, new_token).json()["access_state"] == "ready"


def test_token_only_reaches_its_own_session(client: TestClient, db: Session) -> None:
    first, first_token = linked_session(db)
    second, second_token = linked_session(db)
    first_name = session_candidate(db, first).full_name
    second_name = session_candidate(db, second).full_name
    assert get(client, first_token).json()["candidate"]["full_name"] == first_name
    assert get(client, second_token).json()["candidate"]["full_name"] == second_name


def test_deactivated_hr_keeps_open_interview_accessible(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    session, token = linked_session(
        db,
        available_from=get_datetime_utc() - timedelta(minutes=1),
        available_until=get_datetime_utc() + timedelta(hours=1),
    )
    assert session.created_by is not None
    response = client.delete(
        f"{settings.API_V1_STR}/users/{session.created_by}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    db.refresh(session)
    assert session.status == SessionStatus.open
    assert get(client, token).json()["access_state"] == "ready"
