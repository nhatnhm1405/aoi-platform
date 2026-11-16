from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import User
from app.repositories.item import ItemRepository
from app.repositories.system import SystemRepository
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPayload
from app.services.auth import AuthService
from app.services.health import HealthService
from app.services.item import ItemService
from app.services.user import UserService

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


# Repositories: receive the DB session.
def get_user_repository(session: SessionDep) -> UserRepository:
    return UserRepository(session)


def get_item_repository(session: SessionDep) -> ItemRepository:
    return ItemRepository(session)


def get_system_repository(session: SessionDep) -> SystemRepository:
    return SystemRepository(session)


UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
ItemRepositoryDep = Annotated[ItemRepository, Depends(get_item_repository)]
SystemRepositoryDep = Annotated[SystemRepository, Depends(get_system_repository)]


# Services: receive repositories (or other services).
def get_user_service(user_repo: UserRepositoryDep) -> UserService:
    return UserService(user_repo)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


def get_auth_service(user_service: UserServiceDep) -> AuthService:
    return AuthService(user_service)


def get_item_service(item_repo: ItemRepositoryDep) -> ItemService:
    return ItemService(item_repo)


def get_health_service(system_repo: SystemRepositoryDep) -> HealthService:
    return HealthService(system_repo)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
ItemServiceDep = Annotated[ItemService, Depends(get_item_service)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


def get_current_user(user_service: UserServiceDep, token: TokenDep) -> User:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    if token_data.sub is None:
        raise HTTPException(status_code=404, detail="User not found")
    user = user_service.get_user(token_data.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user
