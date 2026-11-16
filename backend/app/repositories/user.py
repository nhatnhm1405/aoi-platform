import uuid
from datetime import datetime

from sqlmodel import Session, col, func, select

from app.models import User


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

    def list_page(self, *, skip: int, limit: int) -> tuple[list[User], int]:
        count = self.session.exec(select(func.count()).select_from(User)).one()
        statement = (
            select(User).order_by(col(User.created_at).desc()).offset(skip).limit(limit)
        )
        return list(self.session.exec(statement).all()), count

    def save(self, user: User) -> User:
        """Insert or update `user`, commit, and return it refreshed."""
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def soft_delete(
        self, user: User, *, deleted_by: uuid.UUID | None, at: datetime
    ) -> None:
        """Deactivate `user` (DB v0.2 soft delete); the row is kept."""
        user.deleted_at = at
        user.deleted_by = deleted_by
        self.save(user)
