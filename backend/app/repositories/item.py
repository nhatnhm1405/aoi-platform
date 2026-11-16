import uuid

from sqlmodel import Session, col, func, select

from app.models import Item


class ItemRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, item_id: uuid.UUID) -> Item | None:
        return self.session.get(Item, item_id)

    def list_page(
        self, *, skip: int, limit: int, owner_id: uuid.UUID | None = None
    ) -> tuple[list[Item], int]:
        """List items, newest first. `owner_id=None` returns every owner's items."""
        count_statement = select(func.count()).select_from(Item)
        statement = select(Item).order_by(col(Item.created_at).desc())
        if owner_id is not None:
            count_statement = count_statement.where(Item.owner_id == owner_id)
            statement = statement.where(Item.owner_id == owner_id)
        count = self.session.exec(count_statement).one()
        items = self.session.exec(statement.offset(skip).limit(limit)).all()
        return list(items), count

    def save(self, item: Item) -> Item:
        """Insert or update `item`, commit, and return it refreshed."""
        self.session.add(item)
        self.session.commit()
        self.session.refresh(item)
        return item

    def delete(self, item: Item) -> None:
        self.session.delete(item)
        self.session.commit()
