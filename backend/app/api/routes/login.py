from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import (
    AuthServiceDep,
    CurrentUser,
    UserServiceDep,
    require_role,
)
from app.models import UserRole
from app.schemas.auth import NewPassword, Token
from app.schemas.common import Message
from app.schemas.user import UserPublic
from app.utils import (
    generate_password_reset_token,
    generate_reset_password_email,
    send_email,
)

router = APIRouter(tags=["login"])


@router.post("/login/access-token")
def login_access_token(
    auth_service: AuthServiceDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    """
    OAuth2 compatible token login, get an access token for future requests
    """
    return auth_service.login(email=form_data.username, password=form_data.password)


@router.post("/login/test-token", response_model=UserPublic)
def test_token(current_user: CurrentUser) -> Any:
    """
    Test access token
    """
    return current_user


@router.post("/password-recovery/{email}")
def recover_password(email: str, user_service: UserServiceDep) -> Message:
    """
    Password Recovery
    """
    user = user_service.get_user_by_email(email)

    # Always return the same response to prevent email enumeration attacks
    # Only send email if user actually exists
    if user:
        password_reset_token = generate_password_reset_token(email=email)
        email_data = generate_reset_password_email(
            email_to=user.email, email=email, token=password_reset_token
        )
        send_email(
            email_to=user.email,
            subject=email_data.subject,
            html_content=email_data.html_content,
        )
    return Message(
        message="If that email is registered, we sent a password recovery link"
    )


@router.post("/reset-password/")
def reset_password(auth_service: AuthServiceDep, body: NewPassword) -> Message:
    """
    Reset password
    """
    return auth_service.reset_password(token=body.token, new_password=body.new_password)


@router.post(
    "/password-recovery-html-content/{email}",
    dependencies=[Depends(require_role(UserRole.admin))],
    response_class=HTMLResponse,
)
def recover_password_html_content(email: str, user_service: UserServiceDep) -> Any:
    """
    HTML Content for Password Recovery
    """
    user = user_service.get_user_by_email(email)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="The user with this username does not exist in the system.",
        )
    password_reset_token = generate_password_reset_token(email=email)
    email_data = generate_reset_password_email(
        email_to=user.email, email=email, token=password_reset_token
    )

    return HTMLResponse(
        content=email_data.html_content, headers={"subject:": email_data.subject}
    )
