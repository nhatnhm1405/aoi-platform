import uuid
from datetime import datetime

from sqlalchemy import ColumnElement
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, or_, select

from app.models import User, UserRole

# Partial unique index on lower(email) for rows not deleted (DB v0.2)
EMAIL_UNIQUE_INDEX = "uq_users_email_lower"


class EmailTakenError(Exception):
    """An active user already has this email (raised by the unique index)."""


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: uuid.UUID | str) -> User | None:
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Case-insensitive lookup; includes soft-deleted (deactivated) users."""
        statement = (
            select(User)
            .where(func.lower(User.email) == email.lower())
            .order_by(col(User.deleted_at).is_(None).desc())
        )
        return self.session.exec(statement).first()

    def get_active_by_email(self, email: str) -> User | None:
        """Case-insensitive lookup among users not deactivated."""
        statement = select(User).where(
            func.lower(User.email) == email.lower(), col(User.deleted_at).is_(None)
        )
        return self.session.exec(statement).first()

    def list_page(
        self,
        *,
        skip: int,
        limit: int,
        role: UserRole | None = None,
        q: str | None = None,
        include_deleted: bool = False,
    ) -> tuple[list[User], int]:
        conditions: list[ColumnElement[bool]] = []
        if not include_deleted:
            conditions.append(col(User.deleted_at).is_(None))
        if role is not None:
            conditions.append(col(User.role) == role)
        if q:
            # Plain substring match: escape the LIKE wildcards in the search text
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            conditions.append(
                or_(
                    col(User.email).ilike(pattern, escape="\\"),
                    col(User.full_name).ilike(pattern, escape="\\"),
                )
            )
        count = self.session.exec(
            select(func.count()).select_from(User).where(*conditions)
        ).one()
        statement = (
            select(User)
            .where(*conditions)
            .order_by(col(User.created_at).desc(), col(User.id))
            .offset(skip)
            .limit(limit)
        )
        return list(self.session.exec(statement).all()), count

    def save(self, user: User) -> User:
        """Insert or update `user`, commit, and return it refreshed.

        Raises `EmailTakenError` when another active user has the same email.
        """
        self.session.add(user)
        try:
            self.session.commit()
        except IntegrityError as error:
            self.session.rollback()
            constraint = getattr(
                getattr(error.orig, "diag", None), "constraint_name", None
            )
            if constraint == EMAIL_UNIQUE_INDEX:
                raise EmailTakenError from error
            raise
        self.session.refresh(user)
        return user

    def soft_delete(
        self, user: User, *, deleted_by: uuid.UUID | None, at: datetime
    ) -> None:
        """Deactivate `user` (DB v0.2 soft delete); the row is kept."""
        user.deleted_at = at
        user.deleted_by = deleted_by
        self.save(user)
