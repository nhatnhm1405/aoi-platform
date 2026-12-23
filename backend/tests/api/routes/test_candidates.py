import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import Candidate, JobPosition, JobStatus, SessionStatus, User, UserRole
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position, make_session

URL = f"{settings.API_V1_STR}/candidates/"


@pytest.fixture
def hr_position(db: Session) -> tuple[User, JobPosition]:
    hr = make_user(db, UserRole.hr)
    return hr, make_position(db, hr)


def body(position: JobPosition, **changes: Any) -> dict[str, Any]:
    return {
        "full_name": "  Test Candidate  ",
        "email": f"{uuid.uuid4()}@example.com",
        "phone": "0123456789",
        "job_position_id": str(position.id),
        **changes,
    }


def test_lifecycle(
    client: TestClient, db: Session, hr_position: tuple[User, JobPosition]
) -> None:
    hr, position = hr_position
    headers = headers_for(hr)
    payload = body(position)
    response = client.post(URL, headers=headers, json=payload)
    assert response.status_code == 201
    candidate_id = response.json()["id"]
    assert response.json()["full_name"] == "Test Candidate"
    assert response.json()["status"] == "new"
    assert response.json()["job_position_title"] == position.title
    assert response.json()["has_cv"] is False
    assert (
        not {"cv_file_path", "created_by", "updated_by", "deleted_by"}
        & response.json().keys()
    )
    saved = db.get(Candidate, uuid.UUID(candidate_id))
    assert saved is not None and saved.created_by == hr.id
    response = client.patch(
        URL + candidate_id,
        headers=headers,
        json={"full_name": "Edited Name", "phone": None},
    )
    assert response.status_code == 200
    assert response.json()["phone"] is None
    db.refresh(saved)
    assert saved.updated_by == hr.id
    detail = client.get(URL + candidate_id, headers=headers)
    assert detail.status_code == 200 and detail.json()["sessions"] == []
    result = client.get(URL, headers=headers, params={"q": payload["email"].upper()})
    assert result.json()["count"] == 1
    assert client.delete(URL + candidate_id, headers=headers).status_code == 204
    db.refresh(saved)
    assert saved.deleted_at is not None and saved.deleted_by == hr.id
    assert client.get(URL + candidate_id, headers=headers).status_code == 404
    assert client.patch(URL + candidate_id, headers=headers, json={}).status_code == 404
    assert client.delete(URL + candidate_id, headers=headers).status_code == 404
    assert (
        client.get(URL, headers=headers, params={"q": payload["email"]}).json()["count"]
        == 0
    )
    assert client.post(URL, headers=headers, json=payload).status_code == 201


def test_admin_read_only(
    client: TestClient,
    db: Session,
    superuser_token_headers: dict[str, str],
    hr_position: tuple[User, JobPosition],
) -> None:
    hr, position = hr_position
    candidate = make_candidate(db, hr, position)
    assert client.get(URL, headers=superuser_token_headers).status_code == 200
    assert (
        client.get(URL + str(candidate.id), headers=superuser_token_headers).status_code
        == 200
    )
    for method, path, payload in (
        ("post", URL, body(position)),
        ("patch", URL + str(candidate.id), {"full_name": "Denied"}),
        ("delete", URL + str(candidate.id), None),
    ):
        response = client.request(
            method, path, headers=superuser_token_headers, json=payload
        )
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "FORBIDDEN_ROLE"


def test_duplicate_create_update_and_other_position(
    client: TestClient, db: Session, hr_position: tuple[User, JobPosition]
) -> None:
    hr, position = hr_position
    headers = headers_for(hr)
    first = make_candidate(db, hr, position)
    second = make_candidate(db, hr, position)
    response = client.post(
        URL, headers=headers, json=body(position, email=first.email.upper())
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_DUPLICATE"
    response = client.patch(
        URL + str(second.id), headers=headers, json={"email": first.email.upper()}
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_DUPLICATE"
    # Failed writes roll back and leave the original record intact.
    assert (
        client.get(URL + str(second.id), headers=headers).json()["email"]
        == second.email
    )
    other = make_position(db, hr)
    assert (
        client.post(
            URL, headers=headers, json=body(other, email=first.email)
        ).status_code
        == 201
    )
    response = client.patch(
        URL + str(second.id), headers=headers, json={"email": second.email.upper()}
    )
    assert response.status_code == 200
    response = client.patch(
        URL + str(first.id), headers=headers, json={"job_position_id": str(other.id)}
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_DUPLICATE"


def test_position_guards(
    client: TestClient, db: Session, hr_position: tuple[User, JobPosition]
) -> None:
    hr, position = hr_position
    headers = headers_for(hr)
    candidate = make_candidate(db, hr, position)
    other = make_position(db, hr)
    url = URL + str(candidate.id)
    response = client.patch(
        url, headers=headers, json={"job_position_id": str(other.id)}
    )
    assert response.status_code == 200
    assert response.json()["job_position_id"] == str(other.id)
    position.status = JobStatus.closed
    db.add(position)
    db.commit()
    for method, path, payload in (
        ("post", URL, body(position)),
        ("patch", url, {"job_position_id": str(position.id)}),
    ):
        response = client.request(method, path, headers=headers, json=payload)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "JOB_POSITION_CLOSED"
    for missing in (uuid.uuid4(),):
        assert (
            client.post(
                URL, headers=headers, json=body(position, job_position_id=str(missing))
            ).status_code
            == 404
        )
        assert (
            client.patch(
                url, headers=headers, json={"job_position_id": str(missing)}
            ).status_code
            == 404
        )
    # Existing candidate fields remain editable after the position closes.
    other.status = JobStatus.closed
    db.add(other)
    db.commit()
    assert client.patch(url, headers=headers, json={"phone": "123"}).status_code == 200
    other.deleted_at = position.created_at
    db.add(other)
    db.commit()
    assert client.post(URL, headers=headers, json=body(other)).status_code == 404


@pytest.mark.parametrize("session_status", list(SessionStatus))
def test_session_guards(
    client: TestClient,
    db: Session,
    hr_position: tuple[User, JobPosition],
    session_status: SessionStatus,
) -> None:
    hr, position = hr_position
    candidate = make_candidate(db, hr, position)
    session = make_session(db, candidate, status=session_status)
    other = make_position(db, hr)
    headers = headers_for(hr)
    url = URL + str(candidate.id)
    response = client.patch(
        url, headers=headers, json={"job_position_id": str(other.id)}
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_HAS_SESSIONS"
    # Sending the unchanged position is allowed, even with sessions.
    assert (
        client.patch(
            url,
            headers=headers,
            json={"job_position_id": str(position.id), "full_name": "Updated"},
        ).status_code
        == 200
    )
    detail = client.get(url, headers=headers).json()
    assert detail["sessions"][0]["id"] == str(session.id)
    assert set(detail["sessions"][0]) == {
        "id",
        "status",
        "hr_decision",
        "created_at",
        "completed_at",
    }
    response = client.delete(url, headers=headers)
    if session_status in (SessionStatus.open, SessionStatus.in_progress):
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "CANDIDATE_HAS_ACTIVE_SESSION"
    else:
        assert response.status_code == 204


@pytest.mark.parametrize(
    "changes",
    [
        {"full_name": " "},
        {"full_name": "x" * 201},
        {"email": "bad"},
        {"phone": "x" * 31},
        {"job_position_id": "bad"},
        {"full_name": None},
        {"email": None},
        {"job_position_id": None},
    ],
)
def test_invalid_bodies(
    client: TestClient,
    db: Session,
    hr_position: tuple[User, JobPosition],
    changes: dict[str, Any],
) -> None:
    hr, position = hr_position
    headers = headers_for(hr)
    assert (
        client.post(URL, headers=headers, json=body(position, **changes)).status_code
        == 422
    )
    candidate = make_candidate(db, hr, position)
    assert (
        client.patch(URL + str(candidate.id), headers=headers, json=changes).status_code
        == 422
    )


@pytest.mark.parametrize(
    "params",
    [
        {"skip": -1},
        {"limit": 0},
        {"limit": 201},
        {"status": "bad"},
        {"q": "x" * 321},
        {"job_position_id": "bad"},
    ],
)
def test_invalid_filters(
    client: TestClient, hr_position: tuple[User, JobPosition], params: dict[str, Any]
) -> None:
    hr, _position = hr_position
    assert client.get(URL, headers=headers_for(hr), params=params).status_code == 422


def test_search_pagination_and_position_filter(
    client: TestClient, db: Session, hr_position: tuple[User, JobPosition]
) -> None:
    hr, position = hr_position
    headers = headers_for(hr)
    marker = str(uuid.uuid4())
    for name in (f"{marker} Alpha_One", f"{marker} Alpha%Two", f"{marker} Third"):
        candidate = make_candidate(db, hr, position)
        candidate.full_name = name
        db.add(candidate)
    db.commit()
    params = {"q": marker, "job_position_id": str(position.id), "limit": 2}
    first = client.get(URL, headers=headers, params=params).json()
    second = client.get(URL, headers=headers, params={**params, "skip": 2}).json()
    assert first["count"] == second["count"] == 3
    assert len(first["data"]) == 2 and len(second["data"]) == 1
    assert len({item["id"] for item in first["data"] + second["data"]}) == 3
    for literal in ("_", "%"):
        result = client.get(
            URL,
            headers=headers,
            params={"job_position_id": str(position.id), "q": literal},
        ).json()
        assert result["count"] == 1
    assert (
        client.get(
            URL,
            headers=headers,
            params={"q": marker, "job_position_id": str(uuid.uuid4())},
        ).json()["count"]
        == 0
    )
