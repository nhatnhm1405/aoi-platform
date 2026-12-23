import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import (
    AnswerMode,
    Candidate,
    Evaluation,
    EvaluationStatus,
    HrDecision,
    InterviewSession,
    InterviewTurn,
    JobPosition,
    SessionStatus,
    User,
    UserRole,
    get_datetime_utc,
)
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/sessions/"


def list_sessions(client: TestClient, user: User, **params: Any) -> dict[str, Any]:
    response = client.get(URL, headers=headers_for(user), params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def add_turn(
    db: Session,
    interview: InterviewSession,
    question_id: uuid.UUID,
    turn_no: int,
    *,
    follow_up: bool = False,
    answered: bool = True,
    deleted: bool = False,
) -> None:
    now = get_datetime_utc()
    db.add(
        InterviewTurn(
            session_id=interview.id,
            turn_no=turn_no,
            question_id=question_id,
            is_follow_up=follow_up,
            question_text="Question",
            answer_text="Answer" if answered else None,
            answer_mode=AnswerMode.text if answered else None,
            answered_at=now if answered else None,
            deleted_at=now if deleted else None,
        )
    )
    db.commit()


def setup_position(db: Session) -> tuple[User, JobPosition, Candidate]:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    return hr, position, make_candidate(db, hr, position)


def test_list_requires_login(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_admin_and_hr_read_items_newest_first(client: TestClient, db: Session) -> None:
    hr, position, candidate = setup_position(db)
    admin = make_user(db, UserRole.admin)
    older = make_session(db, candidate)
    newer = make_session(db, candidate)
    deleted = make_session(db, candidate, deleted=True)

    for user in (hr, admin):
        body = list_sessions(client, user, job_position_id=str(position.id))
        assert body["count"] == 2
        assert [item["id"] for item in body["data"]] == [str(newer.id), str(older.id)]
        assert str(deleted.id) not in {item["id"] for item in body["data"]}

    item = body["data"][0]
    assert set(item) == {
        "id",
        "status",
        "candidate",
        "job_position",
        "progress",
        "evaluation_status",
        "hr_decision",
        "started_at",
        "ends_at",
        "created_at",
    }
    assert item["candidate"] == {
        "id": str(candidate.id),
        "full_name": candidate.full_name,
        "email": candidate.email,
    }
    assert item["job_position"] == {"id": str(position.id), "title": position.title}
    assert item["status"] == "draft"
    assert item["progress"] == {
        "answered_base": 0,
        "question_count": 1,
        "answered_total": 0,
    }
    assert item["evaluation_status"] is None
    assert item["hr_decision"] == "pending"
    assert item["started_at"] is None and item["ends_at"] is None


def test_progress_counts_answered_base_questions(
    client: TestClient, db: Session
) -> None:
    hr, position, candidate = setup_position(db)
    question = make_question(db, hr)
    started = get_datetime_utc() - timedelta(minutes=5)
    interview = make_session(db, candidate, status=SessionStatus.in_progress)
    interview.question_count = 3
    interview.started_at = started
    db.add(interview)
    db.commit()
    add_turn(db, interview, question.id, 1)
    add_turn(db, interview, question.id, 2, follow_up=True)
    add_turn(db, interview, question.id, 3)
    add_turn(db, interview, question.id, 4, deleted=True)
    add_turn(db, interview, question.id, 5, answered=False)
    empty = make_session(db, candidate)

    body = list_sessions(client, hr, job_position_id=str(position.id))
    items = {item["id"]: item for item in body["data"]}
    assert items[str(interview.id)]["progress"] == {
        "answered_base": 2,
        "question_count": 3,
        "answered_total": 3,
    }
    assert items[str(interview.id)]["status"] == "in_progress"
    ends_at = datetime.fromisoformat(items[str(interview.id)]["ends_at"])
    assert ends_at == started + timedelta(minutes=10)
    assert items[str(empty.id)]["progress"]["answered_total"] == 0


def test_filters_combine_with_and(client: TestClient, db: Session) -> None:
    hr, position, candidate = setup_position(db)
    other_candidate = make_candidate(db, hr, position)
    other_position = make_position(db, hr)
    elsewhere = make_session(db, make_candidate(db, hr, other_position))
    draft = make_session(db, candidate)
    completed = make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        completed_at=get_datetime_utc(),
        decision=HrDecision.pass_,
    )
    other = make_session(
        db,
        other_candidate,
        status=SessionStatus.completed,
        completed_at=get_datetime_utc(),
    )
    db.add(
        Evaluation(
            session_id=completed.id,
            status=EvaluationStatus.completed,
            overall_score=Decimal("7.5"),
            completed_at=get_datetime_utc(),
        )
    )
    db.add(Evaluation(session_id=other.id, status=EvaluationStatus.failed))
    db.commit()
    pid = str(position.id)

    def ids(**params: Any) -> set[str]:
        body = list_sessions(client, hr, **params)
        assert body["count"] == len(body["data"])
        return {item["id"] for item in body["data"]}

    assert ids(job_position_id=pid) == {str(draft.id), str(completed.id), str(other.id)}
    assert ids(job_position_id=str(other_position.id)) == {str(elsewhere.id)}
    assert ids(candidate_id=str(candidate.id)) == {str(draft.id), str(completed.id)}
    assert ids(job_position_id=pid, status="completed") == {
        str(completed.id),
        str(other.id),
    }
    assert ids(job_position_id=pid, status="draft") == {str(draft.id)}
    assert ids(job_position_id=pid, hr_decision="pass") == {str(completed.id)}
    assert ids(job_position_id=pid, evaluation_status="failed") == {str(other.id)}
    assert ids(
        candidate_id=str(candidate.id),
        status="completed",
        evaluation_status="completed",
    ) == {str(completed.id)}
    assert ids(candidate_id=str(candidate.id), evaluation_status="failed") == set()

    items = {
        item["id"]: item
        for item in list_sessions(client, hr, job_position_id=pid)["data"]
    }
    assert items[str(completed.id)]["evaluation_status"] == "completed"
    assert items[str(completed.id)]["hr_decision"] == "pass"
    assert items[str(draft.id)]["evaluation_status"] is None


def test_deleted_evaluation_counts_as_none(client: TestClient, db: Session) -> None:
    hr, position, candidate = setup_position(db)
    interview = make_session(
        db, candidate, status=SessionStatus.completed, completed_at=get_datetime_utc()
    )
    db.add(
        Evaluation(
            session_id=interview.id,
            status=EvaluationStatus.failed,
            deleted_at=get_datetime_utc(),
        )
    )
    db.commit()
    body = list_sessions(client, hr, job_position_id=str(position.id))
    assert body["data"][0]["evaluation_status"] is None
    assert (
        list_sessions(
            client, hr, job_position_id=str(position.id), evaluation_status="failed"
        )["count"]
        == 0
    )


def test_deleted_candidate_keeps_session_history(
    client: TestClient, db: Session
) -> None:
    hr, position, candidate = setup_position(db)
    interview = make_session(
        db, candidate, status=SessionStatus.completed, completed_at=get_datetime_utc()
    )
    candidate.deleted_at = get_datetime_utc()
    db.add(candidate)
    db.commit()
    body = list_sessions(client, hr, job_position_id=str(position.id))
    assert [item["id"] for item in body["data"]] == [str(interview.id)]


def test_pagination(client: TestClient, db: Session) -> None:
    hr, position, candidate = setup_position(db)
    created = [make_session(db, candidate) for _ in range(3)]
    newest_first = [str(s.id) for s in reversed(created)]
    pid = str(position.id)
    first = list_sessions(client, hr, job_position_id=pid, limit=2)
    second = list_sessions(client, hr, job_position_id=pid, limit=2, skip=2)
    assert first["count"] == second["count"] == 3
    assert [item["id"] for item in first["data"] + second["data"]] == newest_first


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 201},
        {"skip": -1},
        {"status": "unknown"},
        {"hr_decision": "maybe"},
        {"evaluation_status": "done"},
        {"job_position_id": "not-a-uuid"},
    ],
)
def test_rejects_invalid_query(
    client: TestClient, db: Session, params: dict[str, Any]
) -> None:
    hr = make_user(db, UserRole.hr)
    response = client.get(URL, headers=headers_for(hr), params=params)
    assert response.status_code == 422


def test_expires_open_sessions_on_read(client: TestClient, db: Session) -> None:
    hr, position, candidate = setup_position(db)
    now = get_datetime_utc()
    due = make_session(db, candidate, status=SessionStatus.open)
    due.available_until = now - timedelta(seconds=1)
    future = make_session(db, candidate, status=SessionStatus.open)
    future.available_until = now + timedelta(hours=1)
    running = make_session(db, candidate, status=SessionStatus.in_progress)
    # A started session keeps its full duration beyond the entry window (#24).
    running.started_at = now - timedelta(minutes=2)
    running.available_until = now - timedelta(minutes=1)
    for row in (due, future, running):
        db.add(row)
    db.commit()

    body = list_sessions(client, hr, job_position_id=str(position.id), status="open")
    assert {item["id"] for item in body["data"]} == {str(future.id)}
    statuses = {
        item["id"]: item["status"]
        for item in list_sessions(client, hr, job_position_id=str(position.id))["data"]
    }
    assert statuses == {
        str(due.id): "expired",
        str(future.id): "open",
        str(running.id): "in_progress",
    }
    db.expire_all()
    assert due.status == SessionStatus.expired
    assert due.updated_by is None
