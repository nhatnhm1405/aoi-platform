"""Role checks of issue #11 (API spec sections 1.1, 1.2 and 2)."""

import uuid
from collections.abc import Generator
from datetime import timedelta
from typing import Annotated

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.api.deps import require_role
from app.core import security
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.models import User, UserRole, get_datetime_utc
from tests.utils.utils import random_email

API = settings.API_V1_STR

# The only endpoints reachable without signing in. `/dev/ai` is registered in
# development only.
PUBLIC_OPERATIONS = {
    ("get", f"{API}/utils/health-check/"),
    ("post", f"{API}/auth/login"),
    ("post", f"{API}/dev/ai/speak"),
    ("post", f"{API}/dev/ai/turn"),
}

ADMIN_OPERATIONS = [
    ("GET", f"{API}/users/"),
    ("POST", f"{API}/users/"),
    ("GET", f"{API}/users/{uuid.uuid4()}"),
    ("PATCH", f"{API}/users/{uuid.uuid4()}"),
    ("DELETE", f"{API}/users/{uuid.uuid4()}"),
    ("POST", f"{API}/users/{uuid.uuid4()}/restore"),
    ("POST", f"{API}/utils/test-email/"),
]

# No business endpoint exists yet, so the dependencies are tried on a small app.
role_app = FastAPI()


@role_app.get("/admin")
def admin_only(user: Annotated[User, Depends(require_role(UserRole.admin))]) -> str:
    return user.role


@role_app.get("/hr")
def hr_only(user: Annotated[User, Depends(require_role(UserRole.hr))]) -> str:
    return user.role


@role_app.get("/both")
def both_roles(
    user: Annotated[User, Depends(require_role(UserRole.admin, UserRole.hr))],
) -> str:
    return user.role


@pytest.fixture(scope="module")
def role_client() -> Generator[TestClient]:
    with TestClient(role_app) as c:
        yield c


def make_user(db: Session, role: UserRole) -> User:
    user = User(
        email=random_email(), full_name="Test User", password_hash="x", role=role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def access_token(
    subject: uuid.UUID | str, *, role: UserRole = UserRole.hr, minutes: int = 5
) -> str:
    return create_access_token(
        subject, role=role, expires_delta=timedelta(minutes=minutes)
    )


def headers_for(user: User) -> dict[str, str]:
    return bearer(access_token(user.id, role=user.role))


def assert_not_authenticated(
    client: TestClient, path: str, headers: dict[str, str] | None = None
) -> None:
    r = client.get(path, headers=headers)
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "NOT_AUTHENTICATED"
    assert r.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    ("path", "role", "allowed"),
    [
        ("/admin", UserRole.admin, True),
        ("/admin", UserRole.hr, False),
        ("/hr", UserRole.hr, True),
        ("/hr", UserRole.admin, False),
        ("/both", UserRole.admin, True),
        ("/both", UserRole.hr, True),
    ],
)
def test_require_role(
    role_client: TestClient, db: Session, path: str, role: UserRole, allowed: bool
) -> None:
    r = role_client.get(path, headers=headers_for(make_user(db, role)))
    if allowed:
        assert r.status_code == 200
        assert r.json() == role.value
    else:
        assert r.status_code == 403
        assert r.json() == {
            "detail": {
                "code": "FORBIDDEN_ROLE",
                "message": "The user doesn't have enough privileges",
            }
        }


@pytest.mark.parametrize("path", ["/admin", "/hr", "/both"])
@pytest.mark.parametrize("role", list(UserRole))
def test_deactivated_user_is_rejected(
    role_client: TestClient, db: Session, role: UserRole, path: str
) -> None:
    """A token issued before the account was deactivated stops working."""
    user = make_user(db, role)
    headers = headers_for(user)
    user.deleted_at = get_datetime_utc()
    db.add(user)
    db.commit()
    assert_not_authenticated(role_client, path, headers)


def test_role_change_applies_to_tokens_already_issued(
    role_client: TestClient, db: Session
) -> None:
    user = make_user(db, UserRole.admin)
    headers = headers_for(user)
    assert role_client.get("/admin", headers=headers).status_code == 200
    user.role = UserRole.hr
    db.add(user)
    db.commit()
    assert role_client.get("/admin", headers=headers).status_code == 403
    assert role_client.get("/hr", headers=headers).status_code == 200


def test_role_in_the_token_is_not_trusted(role_client: TestClient, db: Session) -> None:
    """Access follows the role in the database, not the one in the token."""
    user = make_user(db, UserRole.hr)
    headers = bearer(access_token(user.id, role=UserRole.admin))
    assert role_client.get("/admin", headers=headers).status_code == 403


def test_missing_token_is_rejected(role_client: TestClient) -> None:
    assert_not_authenticated(role_client, "/both")


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        access_token(uuid.uuid4()),  # unknown user
        access_token("not-a-uuid"),
        jwt.encode({}, settings.SECRET_KEY, algorithm=security.ALGORITHM),  # no sub
    ],
    ids=["malformed", "unknown-user", "sub-not-uuid", "no-sub"],
)
def test_invalid_token_is_rejected(role_client: TestClient, token: str) -> None:
    assert_not_authenticated(role_client, "/both", bearer(token))


def test_expired_token_is_rejected(role_client: TestClient, db: Session) -> None:
    user = make_user(db, UserRole.hr)
    token = access_token(user.id, minutes=-1)
    assert_not_authenticated(role_client, "/hr", bearer(token))


def test_token_signed_with_another_key_is_rejected(
    role_client: TestClient, db: Session
) -> None:
    user = make_user(db, UserRole.admin)
    token = jwt.encode(
        {"sub": str(user.id)}, "another-secret-key" * 4, algorithm=security.ALGORITHM
    )
    assert_not_authenticated(role_client, "/admin", bearer(token))


@pytest.mark.parametrize(("method", "path"), ADMIN_OPERATIONS)
def test_admin_endpoints_reject_hr(
    client: TestClient, db: Session, method: str, path: str
) -> None:
    headers = headers_for(make_user(db, UserRole.hr))
    r = client.request(method, path, headers=headers)
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "FORBIDDEN_ROLE"


@pytest.mark.parametrize(("method", "path"), ADMIN_OPERATIONS)
def test_admin_endpoints_let_admin_through(
    client: TestClient, db: Session, method: str, path: str
) -> None:
    """Past the role check: 200, 404 for a made-up id or 422 for no body."""
    headers = headers_for(make_user(db, UserRole.admin))
    r = client.request(method, path, headers=headers)
    assert r.status_code in (200, 404, 422)


def test_every_endpoint_requires_sign_in_unless_public() -> None:
    open_operations = {
        (method, path)
        for path, operations in app.openapi()["paths"].items()
        for method, operation in operations.items()
        if not operation.get("security")
    }
    assert open_operations <= PUBLIC_OPERATIONS
