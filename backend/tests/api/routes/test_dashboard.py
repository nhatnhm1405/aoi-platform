from collections.abc import Generator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.api.deps import get_db
from app.core.config import settings
from app.core.db import engine
from app.main import app
from app.models import (
    HrDecision,
    JobStatus,
    SessionStatus,
    SQLModel,
    User,
    UserRole,
    get_datetime_utc,
)
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/dashboard/summary"


@pytest.fixture
def dashboard(db: Session) -> Generator[tuple[Session, TestClient, User]]:
    # Exact totals need an empty business dataset. A surrounding transaction
    # restores the suite's data even when the endpoint commits late expiry.
    db.commit()
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as session:
            for table in reversed(SQLModel.metadata.sorted_tables):
                if table.name != "users":
                    session.execute(table.delete())
            session.commit()
            hr = make_user(session, UserRole.hr)

            def override_db() -> Generator[Session]:
                yield session

            app.dependency_overrides[get_db] = override_db
            # No lifespan: the background sweep uses another connection and
            # must not race the uncommitted isolated dataset.
            client = TestClient(app)
            try:
                yield session, client, hr
            finally:
                client.close()
                app.dependency_overrides.pop(get_db)
                session.close()
                transaction.rollback()


def summary(client: TestClient, user: User) -> dict[str, Any]:
    response = client.get(URL, headers=headers_for(user))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_empty_summary_and_permissions(
    dashboard: tuple[Session, TestClient, User],
) -> None:
    db, client, hr = dashboard
    expected = {
        "job_positions": {"open": 0, "closed": 0},
        "candidates": {
            "new": 0,
            "interviewing": 0,
            "awaiting_decision": 0,
            "passed": 0,
            "failed": 0,
        },
        "sessions": {
            "draft": 0,
            "open": 0,
            "in_progress": 0,
            "completed": 0,
            "cancelled": 0,
            "expired": 0,
        },
        "decisions": {"pending": 0, "pass": 0, "fail": 0},
    }
    assert summary(client, hr) == expected
    assert summary(client, make_user(db, UserRole.admin)) == expected
    for headers in ({}, {"Authorization": "Bearer invalid"}):
        response = client.get(URL, headers=headers)
        assert response.status_code == 401
        assert response.json()["detail"]["code"] == "NOT_AUTHENTICATED"


def test_counts_include_other_hr_and_exclude_soft_deleted_rows(
    dashboard: tuple[Session, TestClient, User],
) -> None:
    db, client, hr = dashboard
    other_hr = make_user(db, UserRole.hr)
    position = make_position(db, other_hr)
    closed = make_position(db, other_hr)
    closed.status = JobStatus.closed
    deleted = make_position(db, other_hr)
    deleted.deleted_at = get_datetime_utc()
    db.add_all([closed, deleted])
    db.commit()
    candidate = make_candidate(db, other_hr, position)
    deleted_candidate = make_candidate(db, other_hr, closed)
    deleted_candidate.deleted_at = get_datetime_utc()
    db.add(deleted_candidate)
    db.commit()
    # A retained session is counted even when its profile is deleted (#20).
    make_session(db, deleted_candidate, status=SessionStatus.completed)
    make_session(db, candidate, status=SessionStatus.draft)
    make_session(db, candidate, status=SessionStatus.cancelled)
    make_session(db, candidate, status=SessionStatus.expired)
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.pass_,
        completed_at=get_datetime_utc(),
    )
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.fail,
        completed_at=get_datetime_utc(),
        deleted=True,
    )
    result = summary(client, hr)
    assert result["job_positions"] == {"open": 1, "closed": 1}
    assert result["candidates"] == {
        "new": 0,
        "interviewing": 0,
        "awaiting_decision": 0,
        "passed": 1,
        "failed": 0,
    }
    assert result["sessions"] == {
        "draft": 1,
        "open": 0,
        "in_progress": 0,
        "completed": 2,
        "cancelled": 1,
        "expired": 1,
    }
    assert result["decisions"] == {"pending": 1, "pass": 1, "fail": 0}


@pytest.mark.parametrize(
    ("statuses", "decision", "expected"),
    [
        ([], HrDecision.pending, "new"),
        (
            [SessionStatus.draft, SessionStatus.cancelled, SessionStatus.expired],
            HrDecision.pending,
            "new",
        ),
        ([SessionStatus.completed], HrDecision.pending, "awaiting_decision"),
        ([SessionStatus.completed], HrDecision.pass_, "passed"),
        ([SessionStatus.completed], HrDecision.fail, "failed"),
        (
            [SessionStatus.completed, SessionStatus.open],
            HrDecision.fail,
            "interviewing",
        ),
        (
            [SessionStatus.completed, SessionStatus.in_progress],
            HrDecision.pass_,
            "interviewing",
        ),
    ],
)
def test_candidate_totals_match_list_filters(
    dashboard: tuple[Session, TestClient, User],
    statuses: list[SessionStatus],
    decision: HrDecision,
    expected: str,
) -> None:
    db, client, hr = dashboard
    candidate = make_candidate(db, hr, make_position(db, hr))
    for status in statuses:
        make_session(
            db,
            candidate,
            status=status,
            decision=decision
            if status == SessionStatus.completed
            else HrDecision.pending,
            completed_at=get_datetime_utc()
            if status == SessionStatus.completed
            else None,
        )
    result = summary(client, hr)
    assert sum(result["candidates"].values()) == 1
    assert result["candidates"][expected] == 1
    for state, count in result["candidates"].items():
        response = client.get(
            f"{settings.API_V1_STR}/candidates/",
            headers=headers_for(hr),
            params={"status": state},
        )
        assert response.status_code == 200
        assert response.json()["count"] == count


def test_saved_decision_updates_dashboard_and_candidate(
    dashboard: tuple[Session, TestClient, User],
) -> None:
    db, client, hr = dashboard
    candidate = make_candidate(db, hr, make_position(db, hr))
    session = make_session(
        db, candidate, status=SessionStatus.completed, completed_at=get_datetime_utc()
    )
    headers = headers_for(hr)
    for decision, expected in (("pass", "passed"), ("fail", "failed")):
        response = client.put(
            f"{settings.API_V1_STR}/sessions/{session.id}/decision",
            headers=headers,
            json={"decision": decision},
        )
        assert response.status_code == 200
        result = summary(client, hr)
        assert result["decisions"][decision] == sum(result["decisions"].values()) == 1
        assert result["candidates"][expected] == 1
        detail = client.get(
            f"{settings.API_V1_STR}/candidates/{candidate.id}", headers=headers
        ).json()
        assert detail["status"] == expected
        assert detail["sessions"][0]["hr_decision"] == decision


def test_latest_completion_decides_candidate_but_chart_counts_all_completions(
    dashboard: tuple[Session, TestClient, User],
) -> None:
    db, client, hr = dashboard
    candidate = make_candidate(db, hr, make_position(db, hr))
    now = get_datetime_utc()
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.pass_,
        completed_at=now - timedelta(days=1),
    )
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.fail,
        completed_at=now,
    )
    result = summary(client, hr)
    assert result["candidates"]["failed"] == 1
    assert result["candidates"]["passed"] == 0
    assert result["decisions"] == {"pending": 0, "pass": 1, "fail": 1}


def test_expiry_updates_sessions_and_derived_candidates_before_counting(
    dashboard: tuple[Session, TestClient, User],
) -> None:
    db, client, hr = dashboard
    position = make_position(db, hr)
    expired = make_session(
        db, make_candidate(db, hr, position), status=SessionStatus.open
    )
    running = make_session(
        db, make_candidate(db, hr, position), status=SessionStatus.in_progress
    )
    for item in (expired, running):
        item.available_until = get_datetime_utc() - timedelta(minutes=1)
        db.add(item)
    db.commit()
    result = summary(client, hr)
    assert result["sessions"]["open"] == 0
    assert result["sessions"]["expired"] == 1
    assert result["sessions"]["in_progress"] == 1
    assert result["candidates"]["new"] == 1
    assert result["candidates"]["interviewing"] == 1
    db.refresh(expired)
    db.refresh(running)
    assert expired.status == SessionStatus.expired
    assert running.status == SessionStatus.in_progress
