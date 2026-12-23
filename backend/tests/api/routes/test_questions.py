import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import (
    InterviewTurn,
    JobStatus,
    Question,
    QuestionDifficulty,
    QuestionSource,
    QuestionStatus,
    SessionQuestion,
    SessionStatus,
    User,
    UserRole,
    get_datetime_utc,
)
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/questions/"


def payload(**changes: Any) -> dict[str, Any]:
    return {
        "content": f"  Explain transactions {uuid.uuid4()}  ",
        "skill": "  PostgreSQL  ",
        "difficulty": "medium",
        "criteria": "Discuss atomicity and isolation",
        **changes,
    }


def make_question(db: Session, user: User, **changes: Any) -> Question:
    question = Question(
        content=f"Question {uuid.uuid4()}",
        skill="SQL",
        difficulty=QuestionDifficulty.medium,
        created_by=user.id,
        **changes,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


def test_lifecycle_and_audit(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    data = payload()
    response = client.post(URL, headers=headers, json=data)
    assert response.status_code == 201
    created = response.json()
    assert created["content"] == data["content"].strip()
    assert created["skill"] == "PostgreSQL"
    assert created["source"] == "manual" and created["status"] == "active"
    assert created["job_position_id"] is None
    assert not {"created_by", "updated_by", "deleted_by", "deleted_at"} & created.keys()
    question_id = uuid.UUID(created["id"])
    saved = db.get(Question, question_id)
    assert saved is not None and saved.created_by == hr.id
    url = URL + str(question_id)
    assert client.get(url, headers=headers).json() == created
    response = client.patch(
        url,
        headers=headers,
        json={
            "content": " Edited question ",
            "skill": " Python ",
            "difficulty": "hard",
            "criteria": None,
            "status": "archived",
        },
    )
    assert response.status_code == 200
    assert response.json()["content"] == "Edited question"
    assert response.json()["skill"] == "Python"
    assert response.json()["criteria"] is None
    assert response.json()["status"] == "archived"
    assert response.json()["difficulty"] == "hard"
    db.refresh(saved)
    assert saved.updated_by == hr.id
    assert (
        client.patch(url, headers=headers, json={"status": "active"}).status_code == 200
    )
    assert client.delete(url, headers=headers).status_code == 204
    db.refresh(saved)
    assert saved.deleted_at is not None and saved.deleted_by == hr.id
    assert saved.updated_by == hr.id
    for method in ("get", "patch", "delete"):
        response = client.request(
            method, url, headers=headers, **({"json": {}} if method == "patch" else {})
        )
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "NOT_FOUND"
    assert (
        client.get(URL, headers=headers, params={"q": "Edited question"}).json()[
            "count"
        ]
        == 0
    )


@pytest.mark.parametrize("role", [UserRole.admin, UserRole.hr])
def test_permissions_and_shared_hr_data(
    client: TestClient, db: Session, role: UserRole
) -> None:
    owner = make_user(db, UserRole.hr)
    question = make_question(db, owner)
    reader = make_user(db, role)
    headers = headers_for(reader)
    assert client.get(URL, headers=headers).status_code == 200
    url = URL + str(question.id)
    assert client.get(url, headers=headers).status_code == 200
    for method, path, data in (
        ("post", URL, payload()),
        ("patch", url, {"criteria": "Changed"}),
        ("delete", url, None),
    ):
        response = client.request(method, path, headers=headers, json=data)
        assert response.status_code == (
            403
            if role == UserRole.admin
            else (201 if method == "post" else 204 if method == "delete" else 200)
        )
        if role == UserRole.admin:
            assert response.json()["detail"]["code"] == "FORBIDDEN_ROLE"


@pytest.mark.parametrize(
    "changes",
    [
        {"content": " \t"},
        {"skill": "  "},
        {"skill": "x" * 101},
        {"difficulty": "expert"},
        {"status": "disabled"},
        {"content": None},
        {"skill": None},
        {"difficulty": None},
        {"status": None},
        {"source": "ai"},
        {"created_by": str(uuid.uuid4())},
    ],
)
def test_invalid_writes(
    client: TestClient, db: Session, changes: dict[str, Any]
) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    question = make_question(db, hr)
    assert client.post(URL, headers=headers, json=payload(**changes)).status_code == 422
    assert (
        client.patch(URL + str(question.id), headers=headers, json=changes).status_code
        == 422
    )
    db.refresh(question)
    assert question.status == QuestionStatus.active
    assert question.source == QuestionSource.manual


def test_position_assignment_and_clearing(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    position = make_position(db, hr)
    position.status = JobStatus.closed
    db.add(position)
    db.commit()
    response = client.post(
        URL,
        headers=headers,
        json=payload(job_position_id=str(position.id), status="draft"),
    )
    assert response.status_code == 201
    url = URL + response.json()["id"]
    assert response.json()["job_position_id"] == str(position.id)
    assert (
        client.patch(url, headers=headers, json={"job_position_id": None}).json()[
            "job_position_id"
        ]
        is None
    )
    assert (
        client.patch(
            url, headers=headers, json={"job_position_id": str(position.id)}
        ).status_code
        == 200
    )
    for missing in (uuid.uuid4(), position.id):
        if missing == position.id:
            position.deleted_at = get_datetime_utc()
            db.add(position)
            db.commit()
        for method, path, data in (
            ("post", URL, payload(job_position_id=str(missing))),
            ("patch", url, {"job_position_id": str(missing)}),
        ):
            response = client.request(method, path, headers=headers, json=data)
            assert response.status_code == 404
            assert response.json()["detail"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("session_status", list(SessionStatus))
@pytest.mark.parametrize("deleted_part", [None, "session", "link"])
def test_delete_guard(
    client: TestClient,
    db: Session,
    session_status: SessionStatus,
    deleted_part: str | None,
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    session = make_session(
        db, candidate, status=session_status, deleted=deleted_part == "session"
    )
    question = make_question(db, hr)
    db.add(
        SessionQuestion(
            session_id=session.id,
            question_id=question.id,
            order_no=1,
            created_by=hr.id,
            deleted_at=get_datetime_utc() if deleted_part == "link" else None,
        )
    )
    db.commit()
    response = client.delete(URL + str(question.id), headers=headers_for(hr))
    blocked = deleted_part is None and session_status in (
        SessionStatus.draft,
        SessionStatus.open,
        SessionStatus.in_progress,
    )
    assert response.status_code == (409 if blocked else 204)
    db.refresh(question)
    if blocked:
        assert response.json()["detail"]["code"] == "QUESTION_IN_USE"
        assert question.deleted_at is None
    else:
        assert question.deleted_at is not None


def test_edit_preserves_transcript(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    session = make_session(db, candidate, status=SessionStatus.completed)
    question = make_question(db, hr)
    turn = InterviewTurn(
        session_id=session.id,
        question_id=question.id,
        turn_no=1,
        question_text="Original wording",
    )
    db.add(turn)
    db.commit()
    url = URL + str(question.id)
    assert (
        client.patch(
            url, headers=headers_for(hr), json={"content": "Updated bank wording"}
        ).status_code
        == 200
    )
    db.refresh(turn)
    assert turn.question_text == "Original wording"
    assert client.delete(url, headers=headers_for(hr)).status_code == 204
    db.refresh(turn)
    assert turn.question_text == "Original wording"


def test_filters_search_and_pagination(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    position = make_position(db, hr)
    prefix = f"Filter {uuid.uuid4()}"
    expected = []
    for index, (status, difficulty, source, position_id) in enumerate(
        [
            ("active", "easy", "manual", None),
            ("draft", "medium", "ai", position.id),
            ("archived", "hard", "manual", position.id),
        ]
    ):
        response = client.post(
            URL,
            headers=headers,
            json=payload(
                content=f"{prefix} {index}",
                skill=f"Skill_{index}%",
                status=status,
                difficulty=difficulty,
                job_position_id=str(position_id) if position_id else None,
            ),
        )
        assert response.status_code == 201
        question = db.get(Question, uuid.UUID(response.json()["id"]))
        assert question is not None
        question.source = QuestionSource(source)
        db.add(question)
        db.commit()
        expected.append(str(question.id))
    for filters, ids in [
        ({"shared": "true"}, [expected[0]]),
        ({"shared": "false"}, expected[1:]),
        ({"job_position_id": str(position.id)}, expected[1:]),
        ({"skill": "SKILL_1%"}, [expected[1]]),
        ({"difficulty": "hard"}, [expected[2]]),
        ({"status": "active"}, [expected[0]]),
        ({"source": "ai"}, [expected[1]]),
        ({"job_position_id": str(position.id), "shared": "true"}, []),
        (
            {
                "status": "draft",
                "source": "ai",
                "difficulty": "medium",
                "shared": "false",
                "skill": "skill_1%",
                "job_position_id": str(position.id),
            },
            [expected[1]],
        ),
    ]:
        result = client.get(
            URL, headers=headers, params={"q": prefix.upper(), **filters}
        ).json()
        assert result["count"] == len(ids)
        assert {q["id"] for q in result["data"]} == set(ids)
    first = client.get(URL, headers=headers, params={"q": prefix, "limit": 2}).json()
    second = client.get(
        URL, headers=headers, params={"q": prefix, "skip": 2, "limit": 2}
    ).json()
    assert first["count"] == second["count"] == 3
    assert [q["id"] for q in first["data"] + second["data"]] == list(reversed(expected))
    result = client.get(URL, headers=headers, params={"q": "Skill_1%"}).json()
    assert expected[1] in {q["id"] for q in result["data"]}
    assert all(
        "Skill_1%".lower() in q["skill"].lower()
        or "Skill_1%".lower() in q["content"].lower()
        for q in result["data"]
    )


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 201},
        {"skip": -1},
        {"difficulty": "expert"},
        {"status": "deleted"},
        {"source": "unknown"},
        {"shared": "maybe"},
        {"job_position_id": "invalid"},
        {"skill": "x" * 101},
        {"q": "x" * 201},
    ],
)
def test_invalid_filters(
    client: TestClient, db: Session, params: dict[str, Any]
) -> None:
    hr = make_user(db, UserRole.hr)
    assert client.get(URL, headers=headers_for(hr), params=params).status_code == 422


def test_missing_question(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    url = URL + str(uuid.uuid4())
    for method in ("get", "patch", "delete"):
        response = client.request(
            method,
            url,
            headers=headers_for(hr),
            **({"json": {}} if method == "patch" else {}),
        )
        assert response.status_code == 404
