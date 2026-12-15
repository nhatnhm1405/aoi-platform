import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import AdminUser, CurrentUser, UserServiceDep, require_role
from app.models import UserRole
from app.schemas.common import Message
from app.schemas.user import (
    UpdatePassword,
    UserCreate,
    UserPublic,
    UserRoleName,
    UsersPublic,
    UserUpdate,
    UserUpdateMe,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(require_role(UserRole.admin))],
    response_model=UsersPublic,
)
def read_users(
    user_service: UserServiceDep,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    role: UserRoleName | None = None,
    q: Annotated[str | None, Query(max_length=320)] = None,
    include_deleted: bool = False,
) -> Any:
    """
    List accounts, newest first. `q` searches email and full name.
    """
    return user_service.list_users(
        skip=skip, limit=limit, role=role, q=q, include_deleted=include_deleted
    )


@router.post("/", response_model=UserPublic)
def create_user(
    *, user_service: UserServiceDep, user_in: UserCreate, admin: AdminUser
) -> Any:
    """
    Create an Admin or HR account.
    """
    return user_service.create_user(user_in, created_by=admin.id)


@router.patch("/me", response_model=UserPublic)
def update_user_me(
    *, user_service: UserServiceDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> Any:
    """
    Change your own full name.
    """
    return user_service.update_me(current_user, user_in)


@router.patch("/me/password", response_model=Message)
def update_password_me(
    *, user_service: UserServiceDep, body: UpdatePassword, current_user: CurrentUser
) -> Any:
    """
    Change your own password.
    """
    return user_service.update_password_me(current_user, body)


@router.get(
    "/{user_id}",
    dependencies=[Depends(require_role(UserRole.admin))],
    response_model=UserPublic,
)
def read_user_by_id(user_id: uuid.UUID, user_service: UserServiceDep) -> Any:
    """
    Get an account.
    """
    return user_service.get_active_user(user_id)


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    *,
    user_service: UserServiceDep,
    user_id: uuid.UUID,
    user_in: UserUpdate,
    admin: AdminUser,
) -> Any:
    """
    Change an account's full name, role or password.
    """
    return user_service.update_user(user_id, user_in, admin=admin)


@router.delete("/{user_id}")
def delete_user(
    user_service: UserServiceDep, admin: AdminUser, user_id: uuid.UUID
) -> Message:
    """
    Deactivate an account without cancelling its interviews.
    """
    return user_service.delete_user(user_id, admin)


@router.post("/{user_id}/restore", response_model=UserPublic)
def restore_user(
    user_service: UserServiceDep, admin: AdminUser, user_id: uuid.UUID
) -> Any:
    """Restore an account, leaving an active account unchanged."""
    return user_service.restore_user(user_id, admin=admin)
