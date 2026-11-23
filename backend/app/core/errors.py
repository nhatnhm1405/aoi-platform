"""Error bodies of the AOI API: `{"detail": {"code", "message"}}`.

Clients act on `code`, never on `message`. Codes are listed in section 8 of the
API spec; add one here when the first endpoint needs it.
"""

from collections.abc import Mapping
from enum import StrEnum

from fastapi import HTTPException, status


class ErrorCode(StrEnum):
    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    FORBIDDEN_ROLE = "FORBIDDEN_ROLE"


class AppError(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={"code": code.value, "message": message},
            headers=headers,
        )


def not_authenticated() -> AppError:
    """The same answer for every cause, so it reveals nothing about accounts."""
    return AppError(
        status.HTTP_401_UNAUTHORIZED,
        ErrorCode.NOT_AUTHENTICATED,
        "Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def forbidden_role() -> AppError:
    return AppError(
        status.HTTP_403_FORBIDDEN,
        ErrorCode.FORBIDDEN_ROLE,
        "The user doesn't have enough privileges",
    )
