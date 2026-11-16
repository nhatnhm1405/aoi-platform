import uuid
from typing import Any

from fastapi import APIRouter

from app.api.deps import CurrentUser, ItemServiceDep
from app.schemas.common import Message
from app.schemas.item import ItemCreate, ItemPublic, ItemsPublic, ItemUpdate

router = APIRouter(prefix="/items", tags=["items"])


@router.get("/", response_model=ItemsPublic)
def read_items(
    item_service: ItemServiceDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """
    Retrieve items.
    """
    return item_service.list_items(current_user, skip=skip, limit=limit)


@router.get("/{id}", response_model=ItemPublic)
def read_item(
    item_service: ItemServiceDep, current_user: CurrentUser, id: uuid.UUID
) -> Any:
    """
    Get item by ID.
    """
    return item_service.get_item(current_user, id)


@router.post("/", response_model=ItemPublic)
def create_item(
    *, item_service: ItemServiceDep, current_user: CurrentUser, item_in: ItemCreate
) -> Any:
    """
    Create new item.
    """
    return item_service.create_item(current_user, item_in)


@router.put("/{id}", response_model=ItemPublic)
def update_item(
    *,
    item_service: ItemServiceDep,
    current_user: CurrentUser,
    id: uuid.UUID,
    item_in: ItemUpdate,
) -> Any:
    """
    Update an item.
    """
    return item_service.update_item(current_user, id, item_in)


@router.delete("/{id}")
def delete_item(
    item_service: ItemServiceDep, current_user: CurrentUser, id: uuid.UUID
) -> Message:
    """
    Delete an item.
    """
    return item_service.delete_item(current_user, id)
