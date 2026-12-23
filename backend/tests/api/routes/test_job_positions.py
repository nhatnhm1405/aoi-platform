from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import User, UserRole, get_datetime_utc
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position


def test_position_permissions_and_lifecycle(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    hr: User = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    url = f"{settings.API_V1_STR}/job-positions/"
    assert (
        client.post(
            url, headers=superuser_token_headers, json={"title": "Denied"}
        ).status_code
        == 403
    )
    response = client.post(url, headers=headers, json={"title": "Python Engineer"})
    assert response.status_code == 201
    assert response.json()["status"] == "open"
    position_id = response.json()["id"]
    assert (
        client.get(url, headers=superuser_token_headers, params={"q": "python"}).json()[
            "count"
        ]
        >= 1
    )
    assert (
        client.patch(
            url + position_id, headers=headers, json={"status": "closed"}
        ).status_code
        == 200
    )
    assert (
        client.delete(url + position_id, headers=superuser_token_headers).status_code
        == 403
    )
    assert client.delete(url + position_id, headers=headers).status_code == 204
    assert client.get(url + position_id, headers=headers).status_code == 404


def test_candidate_counts_with_search_filters_and_pagination(
    client: TestClient, db: Session
) -> None:
    hr = make_user(db, UserRole.hr)
    headers = headers_for(hr)
    first = make_position(db, hr)
    second = make_position(db, hr)
    marker = str(first.id)
    first.title = f"Count {marker} A"
    second.title = f"Count {marker} B"
    db.add_all([first, second])
    db.commit()
    make_candidate(db, hr, first)
    make_candidate(db, hr, first)
    deleted = make_candidate(db, hr, first)
    deleted.deleted_at = get_datetime_utc()
    db.add(deleted)
    db.commit()
    url = f"{settings.API_V1_STR}/job-positions/"
    response = client.get(url, headers=headers, params={"q": marker, "status": "open"})
    assert response.status_code == 200
    assert response.json()["count"] == 2
    items = response.json()["data"]
    assert {item["id"]: item["candidate_count"] for item in items} == {
        str(first.id): 2,
        str(second.id): 0,
    }
    for page in (0, 1):
        result = client.get(
            url, headers=headers, params={"q": marker, "skip": page, "limit": 1}
        )
        assert result.status_code == 200
        assert result.json()["count"] == 2
        assert result.json()["data"] == [items[page]]
    assert (
        client.get(
            url, headers=headers, params={"q": marker, "status": "closed"}
        ).json()["count"]
        == 0
    )
