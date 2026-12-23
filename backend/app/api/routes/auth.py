from typing import Annotated, Any

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AuthServiceDep, CurrentUser
from app.schemas.auth import CurrentUserPublic, Token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(
    auth_service: AuthServiceDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    """
    Sign in as Admin or HR with email (`username`) and password
    """
    return auth_service.login(email=form_data.username, password=form_data.password)


@router.get("/me", response_model=CurrentUserPublic)
def read_me(current_user: CurrentUser) -> Any:
    """
    Get the signed-in Admin or HR
    """
    return current_user
