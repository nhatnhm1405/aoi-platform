from sqlalchemy import text
from sqlmodel import Session


class SystemRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def ping(self) -> None:
        """Run `SELECT 1` against PostgreSQL. Raises if the database is unreachable."""
        self.session.connection().execute(text("SELECT 1"))
