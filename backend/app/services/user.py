import uuid

from fastapi import HTTPException

from app.core.security import get_password_hash, verify_password
from app.models import User, UserRole, get_datetime_utc
from app.repositories.user import UserRepository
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

# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def _role_for(is_superuser: bool) -> UserRole:
    """The API still speaks `is_superuser`; DB v0.2 stores `role`."""
    return UserRole.admin if is_superuser else UserRole.hr


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    def get_user(self, user_id: uuid.UUID | str) -> User | None:
        return self.user_repo.get(user_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self.user_repo.get_by_email(email)

    def list_users(self, *, skip: int, limit: int) -> UsersPublic:
        users, count = self.user_repo.list_page(skip=skip, limit=limit)
        return UsersPublic(
            data=[UserPublic.model_validate(user) for user in users], count=count
        )

    def create_user(
        self, user_create: UserCreate, *, created_by: uuid.UUID | None = None
    ) -> User:
        db_obj = User(
            email=user_create.email,
            password_hash=get_password_hash(user_create.password),
            # DB v0.2 requires a name; fall back to the email when none is given
            full_name=user_create.full_name or user_create.email,
            role=_role_for(user_create.is_superuser),
            created_by=created_by,
            deleted_at=None if user_create.is_active else get_datetime_utc(),
        )
        return self.user_repo.save(db_obj)

    def create_user_checked(
        self, user_create: UserCreate, *, created_by: uuid.UUID | None = None
    ) -> User:
        """Create a user, rejecting an email that is already registered."""
        if self.user_repo.get_by_email(user_create.email):
            raise HTTPException(
                status_code=400,
                detail="The user with this email already exists in the system.",
            )
        return self.create_user(user_create, created_by=created_by)

    def register_user(self, user_in: UserRegister) -> User:
        if self.user_repo.get_by_email(user_in.email):
            raise HTTPException(
                status_code=400,
                detail="The user with this email already exists in the system",
            )
        return self.create_user(UserCreate.model_validate(user_in))

    def create_private_user(self, *, email: str, password: str, full_name: str) -> User:
        """Create a user without any checks. Development-only endpoint."""
        user = User(
            email=email,
            full_name=full_name,
            password_hash=get_password_hash(password),
            role=UserRole.hr,
        )
        return self.user_repo.save(user)

    def update_user(
        self,
        db_user: User,
        user_in: UserUpdate,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> User:
        user_data = user_in.model_dump(exclude_unset=True)
        if "password" in user_data:
            db_user.password_hash = get_password_hash(user_data["password"])
        if user_data.get("email"):
            db_user.email = user_data["email"]
        if user_data.get("full_name"):
            db_user.full_name = user_data["full_name"]
        if user_data.get("is_superuser") is not None:
            db_user.role = _role_for(user_data["is_superuser"])
        if user_data.get("is_active") is not None:
            if user_data["is_active"]:
                db_user.deleted_at = None
                db_user.deleted_by = None
            elif db_user.deleted_at is None:
                db_user.deleted_at = get_datetime_utc()
                db_user.deleted_by = updated_by
        db_user.updated_by = updated_by
        return self.user_repo.save(db_user)

    def update_user_by_id(
        self,
        user_id: uuid.UUID,
        user_in: UserUpdate,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> User:
        db_user = self.user_repo.get(user_id)
        if not db_user:
            raise HTTPException(
                status_code=404,
                detail="The user with this id does not exist in the system",
            )
        if user_in.email:
            existing_user = self.user_repo.get_by_email(user_in.email)
            if existing_user and existing_user.id != user_id:
                raise HTTPException(
                    status_code=409, detail="User with this email already exists"
                )
        return self.update_user(db_user, user_in, updated_by=updated_by)

    def update_me(self, current_user: User, user_in: UserUpdateMe) -> User:
        if user_in.email:
            existing_user = self.user_repo.get_by_email(user_in.email)
            if existing_user and existing_user.id != current_user.id:
                raise HTTPException(
                    status_code=409, detail="User with this email already exists"
                )
        data = user_in.model_dump(exclude_unset=True)
        if data.get("email"):
            current_user.email = data["email"]
        if data.get("full_name"):
            current_user.full_name = data["full_name"]
        current_user.updated_by = current_user.id
        return self.user_repo.save(current_user)

    def update_password_me(self, current_user: User, body: UpdatePassword) -> Message:
        verified, _ = verify_password(body.current_password, current_user.password_hash)
        if not verified:
            raise HTTPException(status_code=400, detail="Incorrect password")
        if body.current_password == body.new_password:
            raise HTTPException(
                status_code=400,
                detail="New password cannot be the same as the current one",
            )
        current_user.password_hash = get_password_hash(body.new_password)
        current_user.updated_by = current_user.id
        self.user_repo.save(current_user)
        return Message(message="Password updated successfully")

    def delete_me(self, current_user: User) -> Message:
        if current_user.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="Super users are not allowed to delete themselves",
            )
        self.user_repo.soft_delete(
            current_user, deleted_by=current_user.id, at=get_datetime_utc()
        )
        return Message(message="User deleted successfully")

    def get_user_for(self, user_id: uuid.UUID, current_user: User) -> User:
        user = self.user_repo.get(user_id)
        if user == current_user:
            return user
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=403, detail="The user doesn't have enough privileges"
            )
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    def delete_user(self, user_id: uuid.UUID, current_user: User) -> Message:
        user = self.user_repo.get(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if user == current_user:
            raise HTTPException(
                status_code=403,
                detail="Super users are not allowed to delete themselves",
            )
        self.user_repo.soft_delete(
            user, deleted_by=current_user.id, at=get_datetime_utc()
        )
        return Message(message="User deleted successfully")

    def authenticate(self, *, email: str, password: str) -> User | None:
        db_user = self.user_repo.get_by_email(email)
        if not db_user:
            # Prevent timing attacks by running password verification even when user doesn't exist
            # This ensures the response time is similar whether or not the email exists
            verify_password(password, DUMMY_HASH)
            return None
        verified, updated_password_hash = verify_password(
            password, db_user.password_hash
        )
        if not verified:
            return None
        if updated_password_hash:
            db_user.password_hash = updated_password_hash
            self.user_repo.save(db_user)
        return db_user
