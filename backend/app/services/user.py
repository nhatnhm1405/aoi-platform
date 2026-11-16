import uuid

from fastapi import HTTPException

from app.core.security import get_password_hash, verify_password
from app.models import User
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

    def create_user(self, user_create: UserCreate) -> User:
        db_obj = User.model_validate(
            user_create,
            update={"hashed_password": get_password_hash(user_create.password)},
        )
        return self.user_repo.save(db_obj)

    def create_user_checked(self, user_create: UserCreate) -> User:
        """Create a user, rejecting an email that is already registered."""
        if self.user_repo.get_by_email(user_create.email):
            raise HTTPException(
                status_code=400,
                detail="The user with this email already exists in the system.",
            )
        return self.create_user(user_create)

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
            hashed_password=get_password_hash(password),
        )
        return self.user_repo.save(user)

    def update_user(self, db_user: User, user_in: UserUpdate) -> User:
        user_data = user_in.model_dump(exclude_unset=True)
        extra_data = {}
        if "password" in user_data:
            extra_data["hashed_password"] = get_password_hash(user_data["password"])
        db_user.sqlmodel_update(user_data, update=extra_data)
        return self.user_repo.save(db_user)

    def update_user_by_id(self, user_id: uuid.UUID, user_in: UserUpdate) -> User:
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
        return self.update_user(db_user, user_in)

    def update_me(self, current_user: User, user_in: UserUpdateMe) -> User:
        if user_in.email:
            existing_user = self.user_repo.get_by_email(user_in.email)
            if existing_user and existing_user.id != current_user.id:
                raise HTTPException(
                    status_code=409, detail="User with this email already exists"
                )
        current_user.sqlmodel_update(user_in.model_dump(exclude_unset=True))
        return self.user_repo.save(current_user)

    def update_password_me(self, current_user: User, body: UpdatePassword) -> Message:
        verified, _ = verify_password(
            body.current_password, current_user.hashed_password
        )
        if not verified:
            raise HTTPException(status_code=400, detail="Incorrect password")
        if body.current_password == body.new_password:
            raise HTTPException(
                status_code=400,
                detail="New password cannot be the same as the current one",
            )
        current_user.hashed_password = get_password_hash(body.new_password)
        self.user_repo.save(current_user)
        return Message(message="Password updated successfully")

    def delete_me(self, current_user: User) -> Message:
        if current_user.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="Super users are not allowed to delete themselves",
            )
        self.user_repo.delete(current_user)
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
        # Items are removed by the `cascade_delete` relationship on User.
        self.user_repo.delete(user)
        return Message(message="User deleted successfully")

    def authenticate(self, *, email: str, password: str) -> User | None:
        db_user = self.user_repo.get_by_email(email)
        if not db_user:
            # Prevent timing attacks by running password verification even when user doesn't exist
            # This ensures the response time is similar whether or not the email exists
            verify_password(password, DUMMY_HASH)
            return None
        verified, updated_password_hash = verify_password(
            password, db_user.hashed_password
        )
        if not verified:
            return None
        if updated_password_hash:
            db_user.hashed_password = updated_password_hash
            self.user_repo.save(db_user)
        return db_user
