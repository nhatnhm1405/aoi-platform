import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, func
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


def pg_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """Native PostgreSQL enum stored by member *value* (matches the DBML)."""
    return Enum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class AuditMixin(SQLModel):
    """The 6 audit columns of DB v0.2, shared by every table.

    `created_by` is nullable here (candidate, system or AI actions have no
    account). Use `AuditRequiredCreatorMixin` when the DBML says NOT NULL.
    Soft delete: a row is deleted when `deleted_at IS NOT NULL`.
    """

    created_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    created_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    updated_at: datetime = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": get_datetime_utc,
            "nullable": False,
        },
    )
    updated_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")
    deleted_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    deleted_by: uuid.UUID | None = Field(default=None, foreign_key="users.id")


class AuditRequiredCreatorMixin(AuditMixin):
    created_by: uuid.UUID = Field(foreign_key="users.id")
