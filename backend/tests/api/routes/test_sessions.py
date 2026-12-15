import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.models import (
    AnswerMode,
    Evaluation,
    EvaluationStatus,
    InterviewSession,
    InterviewTurn,
    JobStatus,
    QuestionSource,
    QuestionStatus,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    UserRole,
    get_datetime_utc,
)
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/sessions/"


def setup_session(db: Session) -> tuple[dict[str, str], InterviewSession]:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    return headers_for(hr), make_session(db, candidate)


def test_create_detail_update_and_audit(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    start = get_datetime_utc() + timedelta(days=1)
    end = start + timedelta(hours=2)
    response = client.post(
        URL,
        headers=headers,
        json={
            "candidate_id": str(candidate.id),
            "question_count": 3,
            "duration_minutes": 20,
            "available_from": start.isoformat(),
            "available_until": end.isoformat(),
        },
    )
    assert response.status_code == 201
    detail = response.json()
    session_id = uuid.UUID(detail["id"])
    url = URL + str(session_id)
    assert detail["status"] == "draft"
    assert detail["candidate"] == {
        "id": str(candidate.id),
        "full_name": candidate.full_name,
        "email": candidate.email,
    }
    assert detail["job_position"] == {"id": str(position.id), "title": position.title}
    assert detail["questions"] == detail["criteria"] == []
    assert detail["weight_total"] == 0
    assert not detail["has_link"] and not detail["require_camera"]
    assert (
        detail["ends_at"] is detail["end_reason"] is detail["evaluation_status"] is None
    )
    assert detail["progress"] == {
        "answered_base": 0,
        "answered_total": 0,
        "question_count": 3,
    }
    assert (
        not {
            "access_token_hash",
            "created_by",
            "updated_by",
            "deleted_by",
            "deleted_at",
        }
        & detail.keys()
    )
    saved = db.get(InterviewSession, session_id)
    assert saved is not None and saved.created_by == hr.id
    assert saved.access_token_hash is None
    assert client.get(url, headers=headers).json() == detail
    other_hr = make_user(db, UserRole.hr)
    response = client.patch(
        url,
        headers=headers_for(other_hr),
        json={
            "question_count": 2,
            "duration_minutes": 30,
            "require_camera": True,
            "available_from": None,
            "available_until": None,
        },
    )
    assert response.status_code == 200
    edited = response.json()
    assert edited["question_count"] == 2 and edited["duration_minutes"] == 30
    assert (
        edited["require_camera"]
        and edited["available_from"] is edited["available_until"] is None
    )
    db.refresh(saved)
    assert saved.updated_by == other_hr.id and saved.created_by == hr.id
    assert saved.updated_at > saved.created_at


@pytest.mark.parametrize("role", [None, UserRole.admin, UserRole.hr])
def test_permission_matrix(
    client: TestClient, db: Session, role: UserRole | None
) -> None:
    _, session = setup_session(db)
    headers = headers_for(make_user(db, role)) if role else {}
    url = URL + str(session.id)
    candidate_id = str(session.candidate_id)
    response = client.get(url, headers=headers)
    assert response.status_code == (200 if role else 401)
    for method, path, body in [
        (
            "post",
            URL,
            {"candidate_id": candidate_id, "question_count": 1, "duration_minutes": 10},
        ),
        ("patch", url, {"duration_minutes": 15}),
        ("put", url + "/questions", {"question_ids": []}),
        ("put", url + "/criteria", {"items": []}),
        ("post", url + "/criteria/suggestions", None),
        ("post", url + "/cancel", None),
    ]:
        result = client.request(method, path, headers=headers, json=body)
        assert result.status_code == (
            (201 if path == URL else 200)
            if role == UserRole.hr
            else 403
            if role
            else 401
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"question_count": 0},
        {"question_count": -1},
        {"question_count": True},
        {"question_count": 1.5},
        {"question_count": 2_147_483_648},
        {"question_count": None},
        {"duration_minutes": 0},
        {"duration_minutes": 2_147_483_648},
        {"duration_minutes": False},
        {"duration_minutes": None},
        {"available_from": "2026-12-01T12:00:00"},
        {"available_until": "2026-12-02T12:00:00"},
        {"status": "open"},
        {"job_position_id": str(uuid.uuid4())},
        {"created_by": str(uuid.uuid4())},
        {"access_token_hash": "x"},
    ],
)
def test_invalid_create_and_patch(
    client: TestClient, db: Session, changes: dict[str, Any]
) -> None:
    headers, session = setup_session(db)
    body = {
        "candidate_id": str(session.candidate_id),
        "question_count": 1,
        "duration_minutes": 10,
    }
    assert (
        client.post(URL, headers=headers, json={**body, **changes}).status_code == 422
    )
    assert (
        client.patch(URL + str(session.id), headers=headers, json=changes).status_code
        == 422
    )


def test_time_range_validation_including_partial_patch(
    client: TestClient, db: Session
) -> None:
    headers, session = setup_session(db)
    url = URL + str(session.id)
    start = "2026-12-01T12:00:00+07:00"
    end = "2026-12-01T06:00:00Z"
    body = {
        "candidate_id": str(session.candidate_id),
        "question_count": 1,
        "duration_minutes": 10,
        "available_from": start,
        "available_until": start,
    }
    assert client.post(URL, headers=headers, json=body).status_code == 422
    assert (
        client.patch(
            url, headers=headers, json={"available_from": start, "available_until": end}
        ).status_code
        == 200
    )
    for change in [
        {"available_until": start},
        {"available_from": end},
        {"require_camera": None},
    ]:
        assert client.patch(url, headers=headers, json=change).status_code == 422
    assert (
        client.get(url, headers=headers).json()["available_until"]
        == "2026-12-01T06:00:00Z"
    )
    assert (
        client.patch(url, headers=headers, json={"available_from": None}).status_code
        == 200
    )


@pytest.mark.parametrize(
    "blocked", ["candidate_deleted", "position_deleted", "position_closed", "missing"]
)
def test_create_requires_candidate_and_open_position(
    client: TestClient, db: Session, blocked: str
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    if blocked == "candidate_deleted":
        candidate.deleted_at = get_datetime_utc()
    elif blocked == "position_deleted":
        position.deleted_at = get_datetime_utc()
    elif blocked == "position_closed":
        position.status = JobStatus.closed
    db.add(candidate)
    db.add(position)
    db.commit()
    response = client.post(
        URL,
        headers=headers_for(hr),
        json={
            "candidate_id": str(uuid.uuid4() if blocked == "missing" else candidate.id),
            "question_count": 1,
            "duration_minutes": 10,
        },
    )
    assert response.status_code == (409 if blocked == "position_closed" else 404)
    assert not db.exec(
        select(InterviewSession).where(InterviewSession.candidate_id == candidate.id)
    ).all()


@pytest.mark.parametrize("state", list(SessionStatus))
def test_configuration_state_rules(
    client: TestClient, db: Session, state: SessionStatus
) -> None:
    headers, session = setup_session(db)
    session.status = state
    db.add(session)
    db.commit()
    url = URL + str(session.id)
    assert client.get(url, headers=headers).status_code == 200
    expected = 200 if state in (SessionStatus.draft, SessionStatus.open) else 409
    for method, suffix, data in [
        ("patch", "", {"duration_minutes": 15}),
        ("put", "/questions", {"question_ids": []}),
        ("put", "/criteria", {"items": [{"name": "SQL", "weight_percent": 100}]}),
        ("post", "/criteria/suggestions", None),
        ("post", "/cancel", None),
    ]:
        response = client.request(method, url + suffix, headers=headers, json=data)
        if state == SessionStatus.open and method != "post":
            # This fixture has no selected questions or criteria.
            assert response.status_code == 409
            assert response.json()["detail"]["code"] == "SESSION_NOT_READY"
            continue
        assert response.status_code == expected
        if expected == 409:
            assert response.json()["detail"]["code"] == "SESSION_LOCKED"


@pytest.mark.parametrize("deleted", [True, False])
def test_missing_or_deleted_session(
    client: TestClient, db: Session, deleted: bool
) -> None:
    headers, session = setup_session(db)
    if deleted:
        session.deleted_at = get_datetime_utc()
        db.add(session)
        db.commit()
    url = URL + str(session.id if deleted else uuid.uuid4())
    operations: list[tuple[str, str, dict[str, Any] | None]] = [
        ("get", "", None),
        ("patch", "", {}),
        ("put", "/questions", {"question_ids": []}),
        ("put", "/criteria", {"items": []}),
        ("post", "/criteria/suggestions", None),
        ("post", "/cancel", None),
    ]
    for method, suffix, data in operations:
        response = client.request(method, url + suffix, headers=headers, json=data)
        assert response.status_code == 404


def test_question_replacement_order_restore_and_audit(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    session = make_session(db, make_candidate(db, hr, position))
    shared = make_question(db, hr)
    local = make_question(db, hr, job_position_id=position.id, source=QuestionSource.ai)
    url = URL + str(session.id)
    headers = headers_for(hr)

    def replace(ids: list[uuid.UUID]) -> list[str]:
        response = client.put(
            url + "/questions",
            headers=headers,
            json={"question_ids": [str(qid) for qid in ids]},
        )
        assert response.status_code == 200
        assert [q["order_no"] for q in response.json()["questions"]] == list(
            range(1, len(ids) + 1)
        )
        return [q["question_id"] for q in response.json()["questions"]]

    assert replace([shared.id, local.id]) == [str(shared.id), str(local.id)]
    original = db.get(SessionQuestion, (session.id, shared.id))
    assert original is not None and original.created_by == hr.id
    created_at = original.created_at
    assert replace([local.id, shared.id]) == [str(local.id), str(shared.id)]
    assert replace([]) == []
    db.refresh(original)
    assert original.deleted_at is not None and original.deleted_by == hr.id
    assert replace([shared.id]) == [str(shared.id)]
    db.refresh(original)
    assert original.deleted_at is None and original.deleted_by is None
    assert original.created_at == created_at and original.updated_by == hr.id
    # #16 now blocks deletion, but clearing the selection releases it.
    assert (
        client.delete(
            f"{settings.API_V1_STR}/questions/{shared.id}", headers=headers
        ).status_code
        == 409
    )
    replace([])
    assert (
        client.delete(
            f"{settings.API_V1_STR}/questions/{shared.id}", headers=headers
        ).status_code
        == 204
    )


@pytest.mark.parametrize(
    "invalid",
    ["draft", "archived", "deleted", "wrong_position", "missing", "duplicate"],
)
def test_unusable_questions_do_not_replace_saved_set(
    client: TestClient, db: Session, invalid: str
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    session = make_session(db, make_candidate(db, hr, position))
    good = make_question(db, hr)
    bad = make_question(db, hr, source=QuestionSource.ai)
    if invalid in ("draft", "archived"):
        bad.status = QuestionStatus(invalid)
    elif invalid == "deleted":
        bad.deleted_at = get_datetime_utc()
    elif invalid == "wrong_position":
        bad.job_position_id = make_position(db, hr).id
    db.add(bad)
    db.commit()
    headers = headers_for(hr)
    url = URL + str(session.id)
    assert (
        client.put(
            url + "/questions", headers=headers, json={"question_ids": [str(good.id)]}
        ).status_code
        == 200
    )
    bad_id = (
        uuid.uuid4()
        if invalid == "missing"
        else good.id
        if invalid == "duplicate"
        else bad.id
    )
    response = client.put(
        url + "/questions",
        headers=headers,
        json={"question_ids": [str(good.id), str(bad_id)]},
    )
    assert response.status_code == (422 if invalid == "duplicate" else 409)
    if invalid != "duplicate":
        assert response.json()["detail"] == {
            "code": "QUESTION_NOT_USABLE",
            "message": "Some questions are no longer available for this position",
            "errors": [str(bad_id)],
        }
    assert [
        q["question_id"] for q in client.get(url, headers=headers).json()["questions"]
    ] == [str(good.id)]
    # Compatibility contract with #17: an approved AI question becomes usable.
    if invalid == "draft":
        bad.status = QuestionStatus.active
        db.add(bad)
        db.commit()
        assert (
            client.put(
                url + "/questions",
                headers=headers,
                json={"question_ids": [str(bad.id)]},
            ).status_code
            == 200
        )


@pytest.mark.parametrize(
    "items",
    [
        [{"name": "", "weight_percent": 100}],
        [{"name": " ", "weight_percent": 100}],
        [{"name": "x" * 101, "weight_percent": 100}],
        [{"name": "SQL", "weight_percent": 0}],
        [{"name": "SQL", "weight_percent": -1}],
        [{"name": "SQL", "weight_percent": 101}],
        [{"name": "SQL", "weight_percent": "NaN"}],
        [{"name": "SQL", "weight_percent": 1.234}],
        [
            {"name": " SQL ", "weight_percent": 50},
            {"name": "SQL", "weight_percent": 50},
        ],
        [{"name": "SQL", "weight_percent": 100, "created_by": str(uuid.uuid4())}],
    ],
)
def test_invalid_criteria(
    client: TestClient, db: Session, items: list[dict[str, Any]]
) -> None:
    headers, session = setup_session(db)
    response = client.put(
        URL + str(session.id) + "/criteria", headers=headers, json={"items": items}
    )
    assert response.status_code == 422
    assert not db.exec(
        select(SessionCriterion).where(SessionCriterion.session_id == session.id)
    ).all()


def test_criteria_suggestions_rounding_and_explicit_save(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    session = make_session(db, make_candidate(db, hr, make_position(db, hr)))
    headers = headers_for(hr)
    url = URL + str(session.id)
    assert client.post(url + "/criteria/suggestions", headers=headers).json() == {
        "items": []
    }
    ids = []
    for skill in ["SQL", "Python", "Communication", "SQL"]:
        question = make_question(db, hr)
        question.skill = skill
        db.add(question)
        db.commit()
        ids.append(str(question.id))
    assert (
        client.put(
            url + "/questions", headers=headers, json={"question_ids": ids}
        ).status_code
        == 200
    )
    suggestions = client.post(
        url + "/criteria/suggestions?source=questions", headers=headers
    ).json()
    assert [item["name"] for item in suggestions["items"]] == [
        "SQL",
        "Python",
        "Communication",
    ]
    assert [item["weight_percent"] for item in suggestions["items"]] == [
        33.34,
        33.33,
        33.33,
    ]
    assert sum(
        Decimal(str(item["weight_percent"])) for item in suggestions["items"]
    ) == Decimal(100)
    assert client.get(url, headers=headers).json()["criteria"] == []
    response = client.put(url + "/criteria", headers=headers, json=suggestions)
    assert response.status_code == 200 and response.json()["weight_total"] == 100
    old_ids = [uuid.UUID(item["id"]) for item in response.json()["criteria"]]
    assert [item["name"] for item in response.json()["criteria"]] == [
        "SQL",
        "Python",
        "Communication",
    ]
    result = client.put(
        url + "/criteria",
        headers=headers,
        json={
            "items": [
                {"name": " SQL ", "description": "Edited", "weight_percent": 42.25}
            ]
        },
    )
    assert result.status_code == 200 and result.json()["weight_total"] == 42.25
    assert result.json()["criteria"][0]["name"] == "SQL"
    for old_id in old_ids:
        old = db.get(SessionCriterion, old_id)
        assert (
            old is not None and old.deleted_at is not None and old.deleted_by == hr.id
        )
    current_id = uuid.UUID(result.json()["criteria"][0]["id"])
    current = db.get(SessionCriterion, current_id)
    assert current is not None and current.created_by == hr.id
    client.post(url + "/criteria/suggestions", headers=headers)
    assert client.get(url, headers=headers).json()["criteria"][0]["id"] == str(
        current_id
    )
    assert (
        client.post(
            url + "/criteria/suggestions?source=ai", headers=headers
        ).status_code
        == 422
    )
    session.status = SessionStatus.open
    db.add(session)
    db.commit()
    failed = client.put(url + "/criteria", headers=headers, json={"items": []})
    assert (
        failed.status_code == 409
        and failed.json()["detail"]["code"] == "WEIGHT_TOTAL_INVALID"
    )
    assert client.get(url, headers=headers).json()["weight_total"] == 42.25
    assert (
        client.put(url + "/criteria", headers=headers, json=suggestions).json()[
            "weight_total"
        ]
        == 100
    )


def test_session_history_remains_readable_and_progress_is_real(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    session = make_session(db, candidate, status=SessionStatus.completed)
    session.started_at = get_datetime_utc() - timedelta(minutes=10)
    session.completed_at = get_datetime_utc()
    session.access_token_hash = "a" * 64
    candidate.deleted_at = get_datetime_utc()
    db.add(session)
    db.add(candidate)
    question = make_question(db, hr)
    for index, (follow_up, answered, deleted) in enumerate(
        [
            (False, True, False),
            (True, True, False),
            (True, True, True),
            (True, False, False),
        ],
        start=1,
    ):
        db.add(
            InterviewTurn(
                session_id=session.id,
                question_id=question.id,
                turn_no=index,
                question_text="Original",
                is_follow_up=follow_up,
                answer_text="Answer" if answered else None,
                answer_mode=AnswerMode.text if answered else None,
                answered_at=get_datetime_utc() if answered else None,
                deleted_at=get_datetime_utc() if deleted else None,
            )
        )
    db.add(Evaluation(session_id=session.id, status=EvaluationStatus.failed))
    db.commit()
    result = client.get(URL + str(session.id), headers=headers_for(hr))
    assert result.status_code == 200
    detail = result.json()
    assert detail["has_link"] and "access_token_hash" not in detail
    assert detail["progress"] == {
        "answered_base": 1,
        "answered_total": 2,
        "question_count": 1,
    }
    assert detail["ends_at"] is not None and detail["evaluation_status"] == "failed"
    assert detail["end_reason"] == "all_answered"
    session.question_count = 2
    db.add(session)
    db.commit()
    assert (
        client.get(URL + str(session.id), headers=headers_for(hr)).json()["end_reason"]
        == "time_up"
    )


def test_ai_suggestion_requires_approval_before_session_selection(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    position = make_position(db, hr)
    position.description = "Backend developer with Python and SQL skills"
    db.add(position)
    db.commit()
    candidate = make_candidate(db, hr, position)
    api = settings.API_V1_STR
    generated = client.post(
        f"{api}/questions/ai-suggestions",
        headers=headers,
        json={"job_position_id": str(position.id), "count": 2},
    )
    assert generated.status_code == 201
    questions = generated.json()
    assert all(q["source"] == "ai" and q["status"] == "draft" for q in questions)
    created = client.post(
        URL,
        headers=headers,
        json={
            "candidate_id": str(candidate.id),
            "question_count": 1,
            "duration_minutes": 10,
        },
    )
    assert created.status_code == 201
    url = URL + created.json()["id"]
    question_id = questions[0]["id"]
    selected = client.put(
        url + "/questions", headers=headers, json={"question_ids": [question_id]}
    )
    assert selected.status_code == 409
    assert selected.json()["detail"]["code"] == "QUESTION_NOT_USABLE"
    approved = client.post(f"{api}/questions/{question_id}/approve", headers=headers)
    assert approved.status_code == 200 and approved.json()["status"] == "active"
    selected = client.put(
        url + "/questions", headers=headers, json={"question_ids": [question_id]}
    )
    assert selected.status_code == 200
    assert selected.json()["questions"][0]["question_id"] == question_id
    deletion = client.delete(f"{api}/questions/{question_id}", headers=headers)
    assert (
        deletion.status_code == 409
        and deletion.json()["detail"]["code"] == "QUESTION_IN_USE"
    )
    suggestions = client.post(url + "/criteria/suggestions", headers=headers)
    assert suggestions.status_code == 200
    assert suggestions.json()["items"][0]["name"] == questions[0]["skill"]
