import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import EmailStr, StringConstraints
from sqlmodel import Field, SQLModel

# Same values as `UserRole` in `app.models.enums` (schemas never import models).
UserRoleName = Literal["admin", "hr"]

# `users.full_name` is varchar(200) and required in DB v0.2
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


# Admin creates an account (API spec 3.2)
class UserCreate(SQLModel):
    email: EmailStr = Field(max_length=320)
    full_name: FullName
    role: UserRoleName
    password: Password


# Admin edits an account. The email never changes; `password` resets it.
class UserUpdate(SQLModel):
    full_name: FullName | None = None
    role: UserRoleName | None = None
    password: Password | None = None


# A signed-in user edits their own name
class UserUpdateMe(SQLModel):
    full_name: FullName


class UpdatePassword(SQLModel):
    current_password: Password
    new_password: Password


class UserPublic(SQLModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRoleName
    created_at: datetime
    # Set when the account is deactivated (#30)
    deleted_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int
