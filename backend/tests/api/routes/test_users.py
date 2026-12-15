"""Account management of issue #13 (API spec section 3.2)."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.models import User, UserRole, get_datetime_utc
from app.repositories.user import UserRepository
from tests.utils.user import (
    create_random_user,
    user_authentication_headers,
    user_service_for,
)
from tests.utils.utils import random_email, random_lower_string

USERS = f"{settings.API_V1_STR}/users"


def new_user_body(**overrides: Any) -> dict[str, Any]:
    body = {
        "email": random_email(),
        "full_name": "New Person",
        "role": "hr",
        "password": random_lower_string(),
    }
    body.update(overrides)
    return body


def deactivate(db: Session, user: User) -> None:
    user.deleted_at = get_datetime_utc()
    UserRepository(db).save(user)


# --- Create -----------------------------------------------------------------


@pytest.mark.parametrize("role", ["hr", "admin"])
def test_create_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session, role: str
) -> None:
    body = new_user_body(role=role)
    r = client.post(f"{USERS}/", headers=superuser_token_headers, json=body)
    assert r.status_code == 200
    created = r.json()
    assert set(created) == {
        "id",
        "email",
        "full_name",
        "role",
        "created_at",
        "deleted_at",
    }
    assert created["email"] == body["email"]
    assert created["full_name"] == "New Person"
    assert created["role"] == role
    assert created["deleted_at"] is None

    user = db.get(User, uuid.UUID(created["id"]))
    assert user
    admin = user_service_for(db).get_user_by_email(settings.FIRST_SUPERUSER)
    assert admin
    assert user.created_by == admin.id
    # The new account can sign in with the password the Admin chose
    user_authentication_headers(
        client=client, email=body["email"], password=body["password"]
    )


def test_create_user_email_taken(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    existing = create_random_user(db)
    r = client.post(
        f"{USERS}/",
        headers=superuser_token_headers,
        json=new_user_body(email=existing.email.upper()),
    )
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "EMAIL_TAKEN"


def test_create_user_with_email_of_deactivated_account(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    old = create_random_user(db)
    deactivate(db, old)
    r = client.post(
        f"{USERS}/",
        headers=superuser_token_headers,
        json=new_user_body(email=old.email),
    )
    assert r.status_code == 200
    assert r.json()["id"] != str(old.id)


@pytest.mark.parametrize(
    "overrides",
    [
        {"full_name": None},
        {"full_name": "   "},
        {"full_name": "x" * 201},
        {"role": "candidate"},
        {"role": None},
        {"password": "short"},
        {"email": "not-an-email"},
    ],
    ids=[
        "no-name",
        "blank-name",
        "long-name",
        "bad-role",
        "no-role",
        "short-password",
        "bad-email",
    ],
)
def test_create_user_validation(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    overrides: dict[str, Any],
) -> None:
    body = {k: v for k, v in new_user_body(**overrides).items() if v is not None}
    r = client.post(f"{USERS}/", headers=superuser_token_headers, json=body)
    assert r.status_code == 422


def test_create_user_sends_no_email(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The template mailed the password in plain text; that email is gone."""
    sent: list[Any] = []
    monkeypatch.setattr("app.utils.send_email", lambda **kw: sent.append(kw))
    monkeypatch.setattr("app.core.config.settings.SMTP_HOST", "smtp.example.com")
    r = client.post(f"{USERS}/", headers=superuser_token_headers, json=new_user_body())
    assert r.status_code == 200
    assert sent == []


# --- List -------------------------------------------------------------------


def list_users(
    client: TestClient, headers: dict[str, str], **params: Any
) -> dict[str, Any]:
    r = client.get(f"{USERS}/", headers=headers, params=params)
    assert r.status_code == 200
    body: dict[str, Any] = r.json()
    return body


def test_list_users_hides_deactivated_by_default(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    gone = create_random_user(db)
    deactivate(db, gone)
    kept = create_random_user(db)

    for user, listed in ((kept, True), (gone, False)):
        page = list_users(client, superuser_token_headers, q=user.email)
        assert page["count"] == int(listed)

    page = list_users(
        client, superuser_token_headers, q=gone.email, include_deleted=True
    )
    assert page["count"] == 1
    assert page["data"][0]["id"] == str(gone.id)
    assert page["data"][0]["deleted_at"] is not None


def test_list_users_filters_and_search(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tag = random_lower_string()[:10]
    hr = create_random_user(db)
    hr.full_name = f"Hr {tag}"
    UserRepository(db).save(hr)
    admin = create_random_user(db, role="admin")
    admin.full_name = f"Admin {tag.upper()}"
    UserRepository(db).save(admin)

    both = list_users(client, superuser_token_headers, q=tag)
    assert both["count"] == 2
    assert {u["id"] for u in both["data"]} == {str(hr.id), str(admin.id)}

    only_admin = list_users(client, superuser_token_headers, q=tag, role="admin")
    assert [u["id"] for u in only_admin["data"]] == [str(admin.id)]

    by_email = list_users(client, superuser_token_headers, q=hr.email[:12].upper())
    assert str(hr.id) in {u["id"] for u in by_email["data"]}


def test_list_users_search_treats_wildcards_literally(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    page = list_users(client, superuser_token_headers, q="%")
    assert all("%" in u["email"] + u["full_name"] for u in page["data"])


def test_list_users_paging(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    for _ in range(3):
        create_random_user(db)
    first = list_users(client, superuser_token_headers, skip=0, limit=2)
    second = list_users(client, superuser_token_headers, skip=2, limit=2)
    assert len(first["data"]) == 2
    assert first["count"] == second["count"] >= 3
    assert not {u["id"] for u in first["data"]} & {u["id"] for u in second["data"]}


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 201}, {"skip": -1}, {"role": "boss"}]
)
def test_list_users_bad_params(
    client: TestClient, superuser_token_headers: dict[str, str], params: dict[str, Any]
) -> None:
    r = client.get(f"{USERS}/", headers=superuser_token_headers, params=params)
    assert r.status_code == 422


# --- Read -------------------------------------------------------------------


def test_read_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.get(f"{USERS}/{user.id}", headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.json()["email"] == user.email
    assert r.json()["role"] == "hr"


def test_read_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    gone = create_random_user(db)
    deactivate(db, gone)
    for user_id in (uuid.uuid4(), gone.id):
        r = client.get(f"{USERS}/{user_id}", headers=superuser_token_headers)
        assert r.status_code == 404
        assert r.json()["detail"]["code"] == "NOT_FOUND"


def test_hr_cannot_read_own_account_by_id(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    me = user_service_for(db).get_user_by_email(settings.EMAIL_TEST_USER)
    assert me
    r = client.get(f"{USERS}/{me.id}", headers=normal_user_token_headers)
    assert r.status_code == 403


# --- Update -----------------------------------------------------------------


def test_update_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    password = random_lower_string()
    r = client.patch(
        f"{USERS}/{user.id}",
        headers=superuser_token_headers,
        json={"full_name": "Renamed", "role": "admin", "password": password},
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "Renamed"
    assert r.json()["role"] == "admin"

    db.refresh(user)
    assert user.role == UserRole.admin
    verified, _ = verify_password(password, user.password_hash)
    assert verified


def test_update_user_never_changes_email(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    old_email = user.email
    r = client.patch(
        f"{USERS}/{user.id}",
        headers=superuser_token_headers,
        json={"email": random_email(), "full_name": "Same Email"},
    )
    assert r.status_code == 200
    assert r.json()["email"] == old_email


def test_update_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.patch(
        f"{USERS}/{uuid.uuid4()}",
        headers=superuser_token_headers,
        json={"full_name": "Nobody"},
    )
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "NOT_FOUND"


def test_admin_cannot_change_own_role(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    admin = user_service_for(db).get_user_by_email(settings.FIRST_SUPERUSER)
    assert admin
    r = client.patch(
        f"{USERS}/{admin.id}", headers=superuser_token_headers, json={"role": "hr"}
    )
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "CANNOT_MODIFY_SELF"
    db.refresh(admin)
    assert admin.role == UserRole.admin


@pytest.mark.parametrize(
    "body", [{"full_name": ""}, {"role": "boss"}, {"password": "short"}]
)
def test_update_user_validation(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
    body: dict[str, Any],
) -> None:
    user = create_random_user(db)
    r = client.patch(f"{USERS}/{user.id}", headers=superuser_token_headers, json=body)
    assert r.status_code == 422


# --- Self-service -----------------------------------------------------------


def test_update_own_name(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.patch(
        f"{USERS}/me",
        headers=normal_user_token_headers,
        json={"full_name": "My New Name", "email": random_email()},
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "My New Name"
    assert r.json()["email"] == settings.EMAIL_TEST_USER


def test_update_password_me(client: TestClient, db: Session) -> None:
    user = create_random_user(db)
    old_password = random_lower_string()
    user.password_hash = get_password_hash(old_password)
    UserRepository(db).save(user)
    headers = user_authentication_headers(
        client=client, email=user.email, password=old_password
    )

    new_password = random_lower_string()
    r = client.patch(
        f"{USERS}/me/password",
        headers=headers,
        json={"current_password": old_password, "new_password": new_password},
    )
    assert r.status_code == 200
    assert r.json()["message"] == "Password updated successfully"
    db.refresh(user)
    verified, _ = verify_password(new_password, user.password_hash)
    assert verified


def test_update_password_me_incorrect_password(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    new_password = random_lower_string()
    r = client.patch(
        f"{USERS}/me/password",
        headers=superuser_token_headers,
        json={"current_password": new_password, "new_password": new_password},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Incorrect password"


def test_update_password_me_same_password_error(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.patch(
        f"{USERS}/me/password",
        headers=superuser_token_headers,
        json={
            "current_password": settings.FIRST_SUPERUSER_PASSWORD,
            "new_password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "New password cannot be the same as the current one"


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/me"), ("DELETE", "/me"), ("POST", "/signup")],
    ids=["read-me", "delete-me", "signup"],
)
def test_removed_endpoints(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    method: str,
    path: str,
) -> None:
    """`/auth/me` replaces `GET /users/me`; self-delete and signup are gone."""
    r = client.request(method, f"{USERS}{path}", headers=normal_user_token_headers)
    # "me" is not a UUID; the `/{user_id}` routes are Admin only (403 for HR)
    assert r.status_code in (403, 404, 405, 422)


def test_self_delete_does_not_deactivate(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    client.delete(f"{USERS}/me", headers=normal_user_token_headers)
    me = db.exec(select(User).where(User.email == settings.EMAIL_TEST_USER)).one()
    db.refresh(me)
    assert me.deleted_at is None


# --- Deactivate and restore (#30) --------------------------------------------


def test_account_status_requires_login(client: TestClient) -> None:
    url = f"{USERS}/{uuid.uuid4()}"
    assert client.delete(url).status_code == 401
    assert client.post(f"{url}/restore").status_code == 401


def test_delete_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.delete(f"{USERS}/{user.id}", headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.json()["message"] == "User deactivated successfully"
    db.refresh(user)
    assert user.deleted_at is not None


def test_delete_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(f"{USERS}/{uuid.uuid4()}", headers=superuser_token_headers)
    assert r.status_code == 404


def test_delete_self_is_refused(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    admin = user_service_for(db).get_user_by_email(settings.FIRST_SUPERUSER)
    assert admin
    r = client.delete(f"{USERS}/{admin.id}", headers=superuser_token_headers)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "CANNOT_MODIFY_SELF"
    db.refresh(admin)
    assert admin.is_active


def test_public_signup_is_removed(client: TestClient, db: Session) -> None:
    email = random_email()
    r = client.post(
        f"{USERS}/signup", json={"email": email, "password": random_lower_string()}
    )
    assert r.status_code in (401, 404, 405)
    assert db.exec(select(User).where(User.email == email)).first() is None


@pytest.mark.parametrize("role", ["hr", "admin"])
def test_account_lifecycle(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str], role: str
) -> None:
    headers = superuser_token_headers
    admin = user_service_for(db).get_user_by_email(settings.FIRST_SUPERUSER)
    assert admin
    body = new_user_body(role=role)
    created = client.post(f"{USERS}/", headers=headers, json=body).json()
    user = db.get(User, uuid.UUID(created["id"]))
    assert user
    url = f"{USERS}/{user.id}"
    credentials = {"username": body["email"], "password": body["password"]}
    old_headers = user_authentication_headers(
        client=client, email=body["email"], password=body["password"]
    )
    assert client.delete(url, headers=headers).status_code == 200
    db.refresh(user)
    assert user.deleted_at is not None and user.deleted_by == admin.id
    for response in (
        client.delete(url, headers=headers),
        client.patch(url, headers=headers, json={"full_name": "Blocked"}),
    ):
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "NOT_FOUND"
    login = client.post(f"{settings.API_V1_STR}/auth/login", data=credentials)
    assert login.status_code == 401
    assert login.json()["detail"]["code"] == "INVALID_CREDENTIALS"
    me = f"{settings.API_V1_STR}/auth/me"
    assert client.get(me, headers=old_headers).status_code == 401

    restored = client.post(f"{url}/restore", headers=headers)
    assert restored.status_code == 200
    assert restored.json() == created
    db.refresh(user)
    assert user.deleted_at is None and user.deleted_by is None
    assert user.updated_by == admin.id
    login = client.post(f"{settings.API_V1_STR}/auth/login", data=credentials)
    assert login.status_code == 200
    assert client.get(me, headers=old_headers).status_code == 200


def test_restore_active_is_noop(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    user = create_random_user(db)
    before = user.model_dump()
    r = client.post(f"{USERS}/{user.id}/restore", headers=superuser_token_headers)
    assert r.status_code == 200
    db.refresh(user)
    assert user.model_dump() == before


def test_restore_missing(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(f"{USERS}/{uuid.uuid4()}/restore", headers=superuser_token_headers)
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("miss_precheck", [False, True])
def test_restore_email_reused(
    client: TestClient,
    db: Session,
    superuser_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    miss_precheck: bool,
) -> None:
    user = create_random_user(db)
    url = f"{USERS}/{user.id}"
    headers = superuser_token_headers
    assert client.delete(url, headers=headers).status_code == 200
    db.refresh(user)
    audit = (user.deleted_at, user.deleted_by)
    replacement = new_user_body(email=user.email.upper())
    assert (
        client.post(f"{USERS}/", headers=headers, json=replacement).status_code == 200
    )
    if miss_precheck:
        # Force the unique index to catch a conflict missed by the lookup.
        monkeypatch.setattr(UserRepository, "get_active_by_email", lambda *_: None)
    r = client.post(f"{url}/restore", headers=headers)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "EMAIL_TAKEN"
    db.refresh(user)
    assert (user.deleted_at, user.deleted_by) == audit
