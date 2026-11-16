from datetime import timedelta

from fastapi import HTTPException

from app.core import security
from app.core.config import settings
from app.schemas.auth import Token
from app.schemas.common import Message
from app.schemas.user import UserUpdate
from app.services.user import UserService
from app.utils import verify_password_reset_token


class AuthService:
    def __init__(self, user_service: UserService) -> None:
        self.user_service = user_service

    def login(self, *, email: str, password: str) -> Token:
        user = self.user_service.authenticate(email=email, password=password)
        if not user:
            raise HTTPException(status_code=400, detail="Incorrect email or password")
        elif not user.is_active:
            raise HTTPException(status_code=400, detail="Inactive user")
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        return Token(
            access_token=security.create_access_token(
                user.id, expires_delta=access_token_expires
            )
        )

    def reset_password(self, *, token: str, new_password: str) -> Message:
        email = verify_password_reset_token(token=token)
        if not email:
            raise HTTPException(status_code=400, detail="Invalid token")
        user = self.user_service.get_user_by_email(email)
        if not user:
            # Don't reveal that the user doesn't exist - use same error as invalid token
            raise HTTPException(status_code=400, detail="Invalid token")
        elif not user.is_active:
            raise HTTPException(status_code=400, detail="Inactive user")
        self.user_service.update_user(user, UserUpdate(password=new_password))
        return Message(message="Password updated successfully")
