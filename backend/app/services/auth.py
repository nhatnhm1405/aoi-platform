from datetime import timedelta

from app.core import security
from app.core.config import settings
from app.core.errors import invalid_credentials
from app.schemas.auth import Token
from app.services.user import UserService


class AuthService:
    def __init__(self, user_service: UserService) -> None:
        self.user_service = user_service

    def login(self, *, email: str, password: str) -> Token:
        user = self.user_service.authenticate(email=email, password=password)
        if user is None:
            raise invalid_credentials()
        return Token(
            access_token=security.create_access_token(
                user.id,
                role=user.role,
                expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
            )
        )
