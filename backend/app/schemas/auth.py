import uuid

from sqlmodel import SQLModel

from app.schemas.user import UserRoleName


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token. The token also carries `role`, but access is decided by
# the role in the database, so it is not read back here.
class TokenPayload(SQLModel):
    sub: uuid.UUID


# The signed-in user; the frontend picks its menu and routes by `role`
class CurrentUserPublic(SQLModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRoleName
