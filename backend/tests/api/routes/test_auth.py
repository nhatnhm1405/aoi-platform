import jwt
import pytest
from fastapi.testclient import TestClient
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.main import app
from app.models import User, UserRole, get_datetime_utc
from tests.utils.utils import random_email, random_lower_string

API = settings.API_V1_STR
PASSWORD = random_lower_string()


def make_user(
    db: Session,
    *,
    role: UserRole = UserRole.hr,
    email: str | None = None,
    deleted: bool = False,
) -> User:
    user = User(
        email=email or random_email(),
        password_hash=get_password_hash(PASSWORD),
        full_name="Test User",
        role=role,
        deleted_at=get_datetime_utc() if deleted else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200
    body: dict[str, str] = r.json()
    return body


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("role", list(UserRole))
def test_login_returns_a_token_with_the_role(
    client: TestClient, db: Session, role: UserRole
) -> None:
    user = make_user(db, role=role)
    body = login(client, user.email)
    assert set(body) == {"access_token", "token_type"}
    assert body["token_type"] == "bearer"
    payload = jwt.decode(
        body["access_token"], settings.SECRET_KEY, algorithms=[security.ALGORITHM]
    )
    assert payload["sub"] == str(user.id)
    assert payload["role"] == role.value


def test_login_ignores_email_case(client: TestClient, db: Session) -> None:
    user = make_user(db)
    assert login(client, user.email.upper())["access_token"]


def test_first_superuser_can_log_in(client: TestClient) -> None:
    body = login(client, settings.FIRST_SUPERUSER, settings.FIRST_SUPERUSER_PASSWORD)
    assert body["access_token"]


def test_failed_logins_look_the_same(client: TestClient, db: Session) -> None:
    """Unknown email, wrong password and a deactivated account (with the right
    or a wrong password) cannot be told apart."""
    active = make_user(db)
    deactivated = make_user(db, deleted=True)
    attempts = [
        (random_email(), PASSWORD),
        (active.email, "wrong-password"),
        (deactivated.email, PASSWORD),
        (deactivated.email, "wrong-password"),
    ]
    for email, password in attempts:
        r = client.post(
            f"{API}/auth/login", data={"username": email, "password": password}
        )
        assert r.status_code == 401
        assert r.json() == {
            "detail": {
                "code": "INVALID_CREDENTIALS",
                "message": "Incorrect email or password",
            }
        }


def test_login_uses_the_active_account_of_a_reused_email(
    client: TestClient, db: Session
) -> None:
    """DB v0.2: a deactivated account frees its email."""
    old = make_user(db, deleted=True)
    new = make_user(db, email=old.email)
    token = login(client, old.email)["access_token"]
    r = client.get(f"{API}/auth/me", headers=bearer(token))
    assert r.json()["id"] == str(new.id)


def test_login_requires_email_and_password(client: TestClient) -> None:
    assert client.post(f"{API}/auth/login", data={}).status_code == 422


@pytest.mark.parametrize("role", list(UserRole))
def test_read_me(client: TestClient, db: Session, role: UserRole) -> None:
    user = make_user(db, role=role)
    token = login(client, user.email)["access_token"]
    r = client.get(f"{API}/auth/me", headers=bearer(token))
    assert r.status_code == 200
    assert r.json() == {
        "id": str(user.id),
        "email": user.email,
        "full_name": "Test User",
        "role": role.value,
    }


def test_read_me_requires_sign_in(client: TestClient) -> None:
    r = client.get(f"{API}/auth/me")
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.parametrize(
    "path",
    [
        "/login/access-token",
        "/login/test-token",
        "/password-recovery/{email}",
        "/password-recovery-html-content/{email}",
        "/reset-password/",
        "/users/signup",
    ],
)
def test_template_endpoints_are_removed(path: str) -> None:
    assert f"{API}{path}" not in app.openapi()["paths"]


def test_login_with_bcrypt_password_upgrades_to_argon2(
    client: TestClient, db: Session
) -> None:
    """Test that logging in with a bcrypt password hash upgrades it to argon2."""
    email = random_email()
    password = random_lower_string()

    # Create a bcrypt hash directly (simulating legacy password)
    bcrypt_hasher = BcryptHasher()
    bcrypt_hash = bcrypt_hasher.hash(password)
    assert bcrypt_hash.startswith("$2")  # bcrypt hashes start with $2

    user = User(
        email=email,
        password_hash=bcrypt_hash,
        full_name="Test User",
        role=UserRole.hr,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    assert user.password_hash.startswith("$2")

    login_data = {"username": email, "password": password}
    r = client.post(f"{settings.API_V1_STR}/auth/login", data=login_data)
    assert r.status_code == 200
    tokens = r.json()
    assert "access_token" in tokens

    db.refresh(user)

    # Verify the hash was upgraded to argon2
    assert user.password_hash.startswith("$argon2")

    verified, updated_hash = verify_password(password, user.password_hash)
    assert verified
    # Should not need another update since it's already argon2
    assert updated_hash is None


def test_login_with_argon2_password_keeps_hash(client: TestClient, db: Session) -> None:
    """Test that logging in with an argon2 password hash does not update it."""
    email = random_email()
    password = random_lower_string()

    # Create an argon2 hash (current default)
    argon2_hash = get_password_hash(password)
    assert argon2_hash.startswith("$argon2")

    # Create user with argon2 hash
    user = User(
        email=email,
        password_hash=argon2_hash,
        full_name="Test User",
        role=UserRole.hr,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    original_hash = user.password_hash

    login_data = {"username": email, "password": password}
    r = client.post(f"{settings.API_V1_STR}/auth/login", data=login_data)
    assert r.status_code == 200
    tokens = r.json()
    assert "access_token" in tokens

    db.refresh(user)

    assert user.password_hash == original_hash
    assert user.password_hash.startswith("$argon2")
