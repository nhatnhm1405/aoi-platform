import uuid

from sqlmodel import Session, col, func, select

from app.models import User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: uuid.UUID | str) -> User | None:
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == email)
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

    def delete(self, user: User) -> None:
        self.session.delete(user)
        self.session.commit()
