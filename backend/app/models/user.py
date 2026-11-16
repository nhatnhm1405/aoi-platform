import uuid

from sqlalchemy import Index, text
from sqlmodel import Field

from app.models.base import AuditMixin, pg_enum
from app.models.enums import UserRole


class User(AuditMixin, table=True):
    """Internal Admin/HR account (DB v0.2 `users`)."""

    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_users_email_lower",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(max_length=320)
    password_hash: str
    full_name: str = Field(max_length=200)
    role: UserRole = Field(sa_type=pg_enum(UserRole, "user_role"))

    @property
    def is_active(self) -> bool:
        """A deactivated account is a soft-deleted row."""
        return self.deleted_at is None

    @property
    def is_superuser(self) -> bool:
        return self.role == UserRole.admin
