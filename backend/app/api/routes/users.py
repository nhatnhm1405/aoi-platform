import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import (
    CurrentUser,
    UserServiceDep,
    get_current_active_superuser,
)
from app.core.config import settings
from app.models import User
from app.schemas.common import Message
from app.schemas.user import (
    UpdatePassword,
    UserCreate,
    UserPublic,
    UserRegister,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)
from app.utils import generate_new_account_email, send_email

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=UsersPublic,
)
def read_users(user_service: UserServiceDep, skip: int = 0, limit: int = 100) -> Any:
    """
    Retrieve users.
    """
    return user_service.list_users(skip=skip, limit=limit)


@router.post("/", response_model=UserPublic)
def create_user(
    *,
    user_service: UserServiceDep,
    user_in: UserCreate,
    admin: Annotated[User, Depends(get_current_active_superuser)],
) -> Any:
    """
    Create new user.
    """
    user = user_service.create_user_checked(user_in, created_by=admin.id)
    if settings.emails_enabled and user_in.email:
        email_data = generate_new_account_email(
            email_to=user_in.email, username=user_in.email, password=user_in.password
        )
        send_email(
            email_to=user_in.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return user


@router.patch("/me", response_model=UserPublic)
def update_user_me(
    *, user_service: UserServiceDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> Any:
    """
    Update own user.
    """
    return user_service.update_me(current_user, user_in)


@router.patch("/me/password", response_model=Message)
def update_password_me(
    *, user_service: UserServiceDep, body: UpdatePassword, current_user: CurrentUser
) -> Any:
    """
    Update own password.
    """
    return user_service.update_password_me(current_user, body)


@router.get("/me", response_model=UserPublic)
def read_user_me(current_user: CurrentUser) -> Any:
    """
    Get current user.
    """
    return current_user


@router.delete("/me", response_model=Message)
def delete_user_me(user_service: UserServiceDep, current_user: CurrentUser) -> Any:
    """
    Delete own user.
    """
    return user_service.delete_me(current_user)


@router.post("/signup", response_model=UserPublic)
def register_user(user_service: UserServiceDep, user_in: UserRegister) -> Any:
    """
    Create new user without the need to be logged in.
    """
    return user_service.register_user(user_in)


@router.get("/{user_id}", response_model=UserPublic)
def read_user_by_id(
    user_id: uuid.UUID, user_service: UserServiceDep, current_user: CurrentUser
) -> Any:
    """
    Get a specific user by id.
    """
    return user_service.get_user_for(user_id, current_user)


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    *,
    user_service: UserServiceDep,
    user_id: uuid.UUID,
    user_in: UserUpdate,
    admin: Annotated[User, Depends(get_current_active_superuser)],
) -> Any:
    """
    Update a user.
    """
    return user_service.update_user_by_id(user_id, user_in, updated_by=admin.id)


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser)])
def delete_user(
    user_service: UserServiceDep, current_user: CurrentUser, user_id: uuid.UUID
) -> Message:
    """
    Delete a user.
    """
    return user_service.delete_user(user_id, current_user)
