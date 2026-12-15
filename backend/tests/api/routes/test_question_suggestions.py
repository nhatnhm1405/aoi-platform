import uuid
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DataError
from sqlmodel import Session, select

from app.api.deps import get_ai_service
from app.core.config import settings
from app.main import app
from app.models import (
    JobPosition,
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
from app.repositories.question import QuestionRepository
from app.schemas.ai import SuggestedQuestion
from app.services.ai.base import AIInvalidResponseError, AIService, AIUnavailableError
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/questions"


def prepare(db: Session) -> tuple[User, JobPosition]:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    position.description = "Build PostgreSQL services"
    db.commit()
    return hr, position


def ai_draft(db: Session, hr: User, position: JobPosition) -> Question:
    return make_question(
        db,
        hr,
        job_position_id=position.id,
        source=QuestionSource.ai,
        status=QuestionStatus.draft,
    )


def test_replace_only_current_position_ai_drafts(
    client: TestClient, db: Session
) -> None:
    hr, position = prepare(db)
    headers = headers_for(hr)
    body = {"job_position_id": str(position.id), "count": 1}
    old = ai_draft(db, hr, position)
    other = ai_draft(db, hr, make_position(db, hr))
    manual = make_question(
        db, hr, job_position_id=position.id, status=QuestionStatus.draft
    )
    approved = make_question(
        db, hr, job_position_id=position.id, source=QuestionSource.ai
    )
    deleted = ai_draft(db, hr, position)
    deleted.deleted_at = get_datetime_utc()
    db.commit()
    deleted_at = deleted.deleted_at
    assert (
        client.patch(
            f"{URL}/{old.id}", headers=headers, json={"content": "Edited?"}
        ).status_code
        == 200
    )
    first = client.post(f"{URL}/ai-suggestions", headers=headers, json=body)
    assert first.status_code == 201
    db.refresh(old)
    assert old.deleted_at is None
    response = client.post(
        f"{URL}/ai-suggestions", headers=headers, json={**body, "replace_drafts": True}
    )
    assert response.status_code == 201
    [new] = response.json()
    assert new["source"] == "ai" and new["status"] == "draft"
    db.refresh(old)
    assert old.deleted_at is not None and old.deleted_by == old.updated_by == hr.id
    assert (
        client.get(f"{URL}/{first.json()[0]['id']}", headers=headers).status_code == 404
    )
    for saved in (other, manual, approved):
        db.refresh(saved)
        assert saved.deleted_at is None
    db.refresh(deleted)
    assert deleted.deleted_at == deleted_at and deleted.deleted_by is None


@pytest.mark.parametrize(
    "status",
    [
        SessionStatus.draft,
        SessionStatus.open,
        SessionStatus.in_progress,
        SessionStatus.completed,
    ],
)
def test_regenerate_after_returning_linked_question_to_draft(
    client: TestClient, db: Session, status: SessionStatus
) -> None:
    hr, position = prepare(db)
    headers = headers_for(hr)
    session = make_session(db, make_candidate(db, hr, position), status=status)
    question = ai_draft(db, hr, position)
    path = f"{URL}/{question.id}"
    assert client.post(f"{path}/approve", headers=headers).status_code == 200
    db.add(
        SessionQuestion(
            session_id=session.id, question_id=question.id, order_no=1, created_by=hr.id
        )
    )
    db.commit()
    assert (
        client.patch(path, headers=headers, json={"status": "draft"}).status_code == 200
    )
    unused = ai_draft(db, hr, position)
    response = client.post(
        f"{URL}/ai-suggestions",
        headers=headers,
        json={"job_position_id": str(position.id), "replace_drafts": True},
    )
    assert response.status_code == 201
    db.refresh(question)
    db.refresh(unused)
    assert unused.deleted_at is not None
    assert (question.deleted_at is None) == (status != SessionStatus.completed)


def test_suggestions_lifecycle(client: TestClient, db: Session) -> None:
    hr, position = prepare(db)
    headers = headers_for(hr)
    for count in (1, 10):
        response = client.post(
            f"{URL}/ai-suggestions",
            headers=headers,
            json={
                "job_position_id": str(position.id),
                "count": count,
                "skill": " SQL ",
                "difficulty": "hard",
            },
        )
        assert response.status_code == 201
        questions = response.json()
        assert len(questions) == count
        for question in questions:
            assert question["source"] == "ai" and question["status"] == "draft"
            assert question["skill"] == "SQL" and question["difficulty"] == "hard"
            assert question["job_position_id"] == str(position.id)
            assert "created_by" not in question
            saved = db.get(Question, uuid.UUID(question["id"]))
            assert saved is not None and saved.created_by == hr.id
    question_url = f"{URL}/{questions[0]['id']}"
    edited = client.patch(question_url, headers=headers, json={"content": "Edited?"})
    assert edited.status_code == 200 and edited.json()["status"] == "draft"
    approved = client.post(f"{question_url}/approve", headers=headers)
    assert approved.status_code == 200 and approved.json()["status"] == "active"
    assert approved.json()["source"] == "ai"
    saved = db.get(Question, uuid.UUID(approved.json()["id"]))
    assert saved is not None
    db.refresh(saved)
    assert saved.updated_by == hr.id
    repeated = client.post(f"{question_url}/approve", headers=headers)
    assert repeated.status_code == 409
    assert repeated.json()["detail"]["code"] == "INVALID_STATUS"
    assert client.delete(question_url, headers=headers).status_code == 204
    assert client.post(f"{question_url}/approve", headers=headers).status_code == 404


def test_defaults_and_closed_position(client: TestClient, db: Session) -> None:
    hr, position = prepare(db)
    position.status = JobStatus.closed
    db.commit()
    response = client.post(
        f"{URL}/ai-suggestions",
        headers=headers_for(hr),
        json={"job_position_id": str(position.id)},
    )
    assert response.status_code == 201 and len(response.json()) == 5


@pytest.mark.parametrize("description", [None, "", " \n "])
def test_empty_description(
    client: TestClient, db: Session, description: str | None
) -> None:
    hr, position = prepare(db)
    position.description = description
    db.commit()
    ai = Mock(spec=AIService)
    app.dependency_overrides[get_ai_service] = lambda: ai
    try:
        response = client.post(
            f"{URL}/ai-suggestions",
            headers=headers_for(hr),
            json={"job_position_id": str(position.id)},
        )
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "JOB_DESCRIPTION_EMPTY"
        ai.suggest_questions.assert_not_called()
    finally:
        app.dependency_overrides.pop(get_ai_service)


@pytest.mark.parametrize(
    "changes",
    [
        {"count": 0},
        {"count": 11},
        {"skill": " "},
        {"difficulty": "wrong"},
        {"replace_drafts": "invalid"},
        {"source": "manual"},
    ],
)
def test_invalid_request(
    client: TestClient, db: Session, changes: dict[str, object]
) -> None:
    hr, position = prepare(db)
    response = client.post(
        f"{URL}/ai-suggestions",
        headers=headers_for(hr),
        json={"job_position_id": str(position.id), **changes},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("deleted", [False, True])
def test_missing_position(client: TestClient, db: Session, deleted: bool) -> None:
    hr, position = prepare(db)
    position_id = uuid.uuid4()
    if deleted:
        position.deleted_at = get_datetime_utc()
        db.commit()
        position_id = position.id
    response = client.post(
        f"{URL}/ai-suggestions",
        headers=headers_for(hr),
        json={"job_position_id": str(position_id)},
    )
    assert response.status_code == 404


@pytest.mark.parametrize("role", [None, UserRole.admin])
def test_write_permissions(
    client: TestClient, db: Session, role: UserRole | None
) -> None:
    hr, position = prepare(db)
    question = make_question(db, hr, status=QuestionStatus.draft)
    headers = headers_for(make_user(db, role)) if role else {}
    for path, body in (
        (f"{URL}/ai-suggestions", {"job_position_id": str(position.id)}),
        (
            f"{URL}/ai-suggestions",
            {"job_position_id": str(position.id), "replace_drafts": True},
        ),
        (f"{URL}/{question.id}/approve", {}),
    ):
        response = client.post(path, headers=headers, json=body)
        assert response.status_code == (403 if role else 401)


@pytest.mark.parametrize("failure", ["unavailable", "invalid", "count", "blank"])
def test_ai_failure_has_no_writes(
    client: TestClient, db: Session, failure: str
) -> None:
    hr, position = prepare(db)
    ai = Mock(spec=AIService)
    old = ai_draft(db, hr, position)
    valid = SuggestedQuestion(
        content="Explain transactions?", skill="SQL", difficulty="hard"
    )
    if failure in ("unavailable", "invalid"):
        ai.suggest_questions.side_effect = (
            AIUnavailableError("private provider error")
            if failure == "unavailable"
            else AIInvalidResponseError("private provider output")
        )
    else:
        ai.suggest_questions.return_value = (
            [valid]
            if failure == "count"
            else [
                valid,
                SuggestedQuestion(content="   ", skill="SQL", difficulty="hard"),
            ]
        )
    app.dependency_overrides[get_ai_service] = lambda: ai
    try:
        response = client.post(
            f"{URL}/ai-suggestions",
            headers=headers_for(hr),
            json={
                "job_position_id": str(position.id),
                "count": 2,
                "replace_drafts": True,
                "skill": "SQL",
                "difficulty": "hard",
            },
        )
        assert response.status_code == 502
        assert response.json()["detail"]["code"] == "AI_UNAVAILABLE"
        assert "private" not in response.text
        ai.suggest_questions.assert_called_once_with(
            position.description, 2, skill="SQL", difficulty="hard"
        )
        db.refresh(old)
        assert old.deleted_at is None
        assert db.exec(
            select(Question).where(Question.job_position_id == position.id)
        ).all() == [old]
    finally:
        app.dependency_overrides.pop(get_ai_service)


def test_approved_during_regeneration(client: TestClient, db: Session) -> None:
    hr, position = prepare(db)
    old = ai_draft(db, hr, position)
    headers = headers_for(hr)

    def generate(*_args: object, **_kwargs: object) -> list[SuggestedQuestion]:
        assert (
            client.post(f"{URL}/{old.id}/approve", headers=headers).status_code == 200
        )
        return [SuggestedQuestion(content="New?", skill="SQL", difficulty="medium")]

    ai = Mock(spec=AIService)
    ai.suggest_questions.side_effect = generate
    app.dependency_overrides[get_ai_service] = lambda: ai
    try:
        response = client.post(
            f"{URL}/ai-suggestions",
            headers=headers,
            json={
                "job_position_id": str(position.id),
                "count": 1,
                "replace_drafts": True,
            },
        )
        assert response.status_code == 201
        db.refresh(old)
        assert old.status == QuestionStatus.active and old.deleted_at is None
    finally:
        app.dependency_overrides.pop(get_ai_service)


def test_deleted_during_generation(client: TestClient, db: Session) -> None:
    hr, position = prepare(db)
    position_id = position.id

    def generate(*_args: object, **_kwargs: object) -> list[SuggestedQuestion]:
        with Session(db.get_bind()) as other:
            current = other.get(type(position), position_id)
            assert current is not None
            current.deleted_at = get_datetime_utc()
            other.add(current)
            other.commit()
        return [
            SuggestedQuestion(content="Question?", skill="SQL", difficulty="medium")
        ]

    ai = Mock(spec=AIService)
    ai.suggest_questions.side_effect = generate
    app.dependency_overrides[get_ai_service] = lambda: ai
    try:
        response = client.post(
            f"{URL}/ai-suggestions",
            headers=headers_for(hr),
            json={
                "job_position_id": str(position_id),
                "count": 1,
                "replace_drafts": True,
            },
        )
        assert response.status_code == 404
        assert not db.exec(
            select(Question).where(Question.job_position_id == position_id)
        ).all()
    finally:
        app.dependency_overrides.pop(get_ai_service)


def test_batch_write_rolls_back(db: Session) -> None:
    hr, position = prepare(db)
    position_id = position.id
    old = ai_draft(db, hr, position)
    batch = [
        Question(
            content="Valid",
            skill="SQL",
            difficulty=QuestionDifficulty.medium,
            created_by=hr.id,
            job_position_id=position_id,
        ),
        Question(
            content="Invalid",
            skill="x" * 101,
            difficulty=QuestionDifficulty.medium,
            created_by=hr.id,
            job_position_id=position_id,
        ),
    ]
    with pytest.raises(DataError):
        QuestionRepository(db).save_suggestions(
            batch, position_id=position_id, user_id=hr.id, replace_drafts=True
        )
    db.refresh(old)
    assert old.deleted_at is None and old.deleted_by is None
    assert db.exec(
        select(Question).where(Question.job_position_id == position_id)
    ).all() == [old]


@pytest.mark.parametrize("status", [QuestionStatus.active, QuestionStatus.archived])
def test_approve_invalid_status(
    client: TestClient, db: Session, status: QuestionStatus
) -> None:
    hr = make_user(db, UserRole.hr)
    question = make_question(db, hr, status=status)
    response = client.post(f"{URL}/{question.id}/approve", headers=headers_for(hr))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "INVALID_STATUS"


def test_approve_missing(client: TestClient, db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    assert (
        client.post(
            f"{URL}/{uuid.uuid4()}/approve", headers=headers_for(hr)
        ).status_code
        == 404
    )
