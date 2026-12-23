import uuid

from fastapi import HTTPException

from app.core.errors import cannot_modify_self, email_taken, not_found
from app.core.security import get_password_hash, verify_password
from app.models import User, UserRole, get_datetime_utc
from app.repositories.user import EmailTakenError, UserRepository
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

# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    def get_user(self, user_id: uuid.UUID | str) -> User | None:
        return self.user_repo.get(user_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self.user_repo.get_by_email(email)

    def list_users(
        self,
        *,
        skip: int,
        limit: int,
        role: UserRoleName | None = None,
        q: str | None = None,
        include_deleted: bool = False,
    ) -> UsersPublic:
        users, count = self.user_repo.list_page(
            skip=skip,
            limit=limit,
            role=UserRole(role) if role else None,
            q=q.strip() if q else None,
            include_deleted=include_deleted,
        )
        return UsersPublic(
            data=[UserPublic.model_validate(user) for user in users], count=count
        )

    def get_active_user(self, user_id: uuid.UUID) -> User:
        """The user with this id; a deactivated one counts as not found."""
        user = self.user_repo.get(user_id)
        if user is None or not user.is_active:
            raise not_found("User")
        return user

    def create_user(
        self, user_in: UserCreate, *, created_by: uuid.UUID | None = None
    ) -> User:
        """Create an account. The email must be free among active accounts."""
        if self.user_repo.get_active_by_email(user_in.email):
            raise email_taken()
        user = User(
            email=user_in.email,
            password_hash=get_password_hash(user_in.password),
            full_name=user_in.full_name,
            role=UserRole(user_in.role),
            created_by=created_by,
        )
        try:
            return self.user_repo.save(user)
        except EmailTakenError:
            # Another request took the email between the check and the insert
            raise email_taken()

    def update_user(
        self, user_id: uuid.UUID, user_in: UserUpdate, *, admin: User
    ) -> User:
        """Admin edits a name, role or password. The email never changes."""
        user = self.get_active_user(user_id)
        data = user_in.model_dump(exclude_unset=True, exclude_none=True)
        if "role" in data and user.id == admin.id and data["role"] != user.role:
            raise cannot_modify_self("You cannot change your own role")
        if "full_name" in data:
            user.full_name = data["full_name"]
        if "role" in data:
            user.role = UserRole(data["role"])
        if "password" in data:
            user.password_hash = get_password_hash(data["password"])
        user.updated_by = admin.id
        return self.user_repo.save(user)

    def update_me(self, current_user: User, user_in: UserUpdateMe) -> User:
        current_user.full_name = user_in.full_name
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

    def delete_user(self, user_id: uuid.UUID, current_user: User) -> Message:
        user = self.get_active_user(user_id)
        if user.id == current_user.id:
            raise cannot_modify_self("You cannot deactivate your own account")
        self.user_repo.soft_delete(
            user, deleted_by=current_user.id, at=get_datetime_utc()
        )
        return Message(message="User deactivated successfully")

    def restore_user(self, user_id: uuid.UUID, *, admin: User) -> User:
        user = self.user_repo.get(user_id)
        if user is None:
            raise not_found("User")
        if user.is_active:
            return user
        if self.user_repo.get_active_by_email(user.email):
            raise email_taken()
        user.deleted_at = None
        user.deleted_by = None
        user.updated_by = admin.id
        try:
            return self.user_repo.save(user)
        except EmailTakenError:
            # A concurrent request claimed the email after the lookup.
            raise email_taken()

    def authenticate(self, *, email: str, password: str) -> User | None:
        """The active user with these credentials, or None."""
        db_user = self.user_repo.get_by_email(email)
        if not db_user:
            # Prevent timing attacks by running password verification even when user doesn't exist
            # This ensures the response time is similar whether or not the email exists
            verify_password(password, DUMMY_HASH)
            return None
        verified, updated_password_hash = verify_password(
            password, db_user.password_hash
        )
        # Checked after the password, so a deactivated account takes as long
        if not verified or not db_user.is_active:
            return None
        if updated_password_hash:
            db_user.password_hash = updated_password_hash
            self.user_repo.save(db_user)
        return db_user
