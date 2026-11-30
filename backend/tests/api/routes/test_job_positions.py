from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import User, UserRole
from tests.api.test_permissions import headers_for, make_user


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
