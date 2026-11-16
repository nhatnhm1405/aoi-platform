import uuid

from fastapi import HTTPException

from app.models import Item, User
from app.repositories.item import ItemRepository
from app.schemas.common import Message
from app.schemas.item import ItemCreate, ItemPublic, ItemsPublic, ItemUpdate


class ItemService:
    def __init__(self, item_repo: ItemRepository) -> None:
        self.item_repo = item_repo

    def list_items(self, current_user: User, *, skip: int, limit: int) -> ItemsPublic:
        owner_id = None if current_user.is_superuser else current_user.id
        items, count = self.item_repo.list_page(
            skip=skip, limit=limit, owner_id=owner_id
        )
        return ItemsPublic(
            data=[ItemPublic.model_validate(item) for item in items], count=count
        )

    def get_item(self, current_user: User, item_id: uuid.UUID) -> Item:
        item = self.item_repo.get(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")
        if not current_user.is_superuser and (item.owner_id != current_user.id):
            raise HTTPException(status_code=403, detail="Not enough permissions")
        return item

    def create_item(self, current_user: User, item_in: ItemCreate) -> Item:
        item = Item.model_validate(item_in, update={"owner_id": current_user.id})
        return self.item_repo.save(item)

    def update_item(
        self, current_user: User, item_id: uuid.UUID, item_in: ItemUpdate
    ) -> Item:
        item = self.get_item(current_user, item_id)
        item.sqlmodel_update(item_in.model_dump(exclude_unset=True))
        return self.item_repo.save(item)

    def delete_item(self, current_user: User, item_id: uuid.UUID) -> Message:
        item = self.get_item(current_user, item_id)
        self.item_repo.delete(item)
        return Message(message="Item deleted successfully")
