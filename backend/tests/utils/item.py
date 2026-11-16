from sqlmodel import Session

from app.models import Item
from app.repositories.item import ItemRepository
from app.schemas.item import ItemCreate
from app.services.item import ItemService
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def create_random_item(db: Session) -> Item:
    user = create_random_user(db)
    title = random_lower_string()
    description = random_lower_string()
    item_in = ItemCreate(title=title, description=description)
    return ItemService(ItemRepository(db)).create_item(user, item_in)
