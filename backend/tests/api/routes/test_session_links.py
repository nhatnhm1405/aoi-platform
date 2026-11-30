import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.main import expire_sessions
from app.models import InterviewSession, SessionStatus, UserRole, get_datetime_utc
from tests.api.routes.test_questions import make_question
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session


@pytest.mark.parametrize(
    "problem", ["count", "weight", "past", "archived", "deleted_candidate"]
)
def test_open_rejects_changed_conditions(
    client: TestClient, db: Session, problem: str
) -> None:
    from app.models import QuestionStatus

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
