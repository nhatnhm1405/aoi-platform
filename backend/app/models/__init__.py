"""Model layer: SQLModel classes mapped to database tables.

Import every table model here so `SQLModel.metadata` is complete before
Alembic or the engine uses it.
"""

from sqlmodel import SQLModel

from app.models.base import get_datetime_utc
from app.models.item import Item
from app.models.user import User

__all__ = ["Item", "SQLModel", "User", "get_datetime_utc"]
