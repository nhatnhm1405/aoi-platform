from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.models import User
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate, UserRoleName
from app.services.user import UserService
from tests.utils.utils import random_email, random_lower_string


def user_service_for(db: Session) -> UserService:
    return UserService(UserRepository(db))


def user_authentication_headers(
    *, client: TestClient, email: str, password: str
) -> dict[str, str]:
    data = {"username": email, "password": password}

    r = client.post(f"{settings.API_V1_STR}/auth/login", data=data)
    response = r.json()
    auth_token = response["access_token"]
    headers = {"Authorization": f"Bearer {auth_token}"}
    return headers


def create_random_user(db: Session, *, role: UserRoleName = "hr") -> User:
    user_in = UserCreate(
        email=random_email(),
        password=random_lower_string(),
        full_name="Test User",
        role=role,
    )
    return user_service_for(db).create_user(user_in)


def authentication_token_from_email(
    *, client: TestClient, email: str, db: Session
) -> dict[str, str]:
    """
    Return a valid token for the user with given email.

    If the user doesn't exist it is created first.
    """
    password = random_lower_string()
    user = user_service_for(db).get_user_by_email(email)
    if not user:
        user_in_create = UserCreate(
            email=email, password=password, full_name="Test User", role="hr"
        )
        user_service_for(db).create_user(user_in_create)
    else:
        user.password_hash = get_password_hash(password)
        UserRepository(db).save(user)

    return user_authentication_headers(client=client, email=email, password=password)
