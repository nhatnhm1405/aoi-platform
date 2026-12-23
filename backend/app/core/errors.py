"""Error bodies of the AOI API: `{"detail": {"code", "message"}}`.

Clients act on `code`, never on `message`. Codes are listed in section 8 of the
API spec; add one here when the first endpoint needs it.
"""

from collections.abc import Mapping
from enum import StrEnum

from fastapi import HTTPException, status


class ErrorCode(StrEnum):
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    FORBIDDEN_ROLE = "FORBIDDEN_ROLE"
    NOT_FOUND = "NOT_FOUND"
    JOB_POSITION_IN_USE = "JOB_POSITION_IN_USE"
    JOB_POSITION_CLOSED = "JOB_POSITION_CLOSED"
    CANDIDATE_DUPLICATE = "CANDIDATE_DUPLICATE"
    CANDIDATE_HAS_SESSIONS = "CANDIDATE_HAS_SESSIONS"
    CANDIDATE_HAS_ACTIVE_SESSION = "CANDIDATE_HAS_ACTIVE_SESSION"
    QUESTION_IN_USE = "QUESTION_IN_USE"
    QUESTION_NOT_USABLE = "QUESTION_NOT_USABLE"
    SESSION_LOCKED = "SESSION_LOCKED"
    SESSION_NOT_READY = "SESSION_NOT_READY"
    WEIGHT_TOTAL_INVALID = "WEIGHT_TOTAL_INVALID"
    JOB_DESCRIPTION_EMPTY = "JOB_DESCRIPTION_EMPTY"
    AI_UNAVAILABLE = "AI_UNAVAILABLE"
    INVALID_STATUS = "INVALID_STATUS"
    EMAIL_TAKEN = "EMAIL_TAKEN"
    CANNOT_MODIFY_SELF = "CANNOT_MODIFY_SELF"
    INVALID_TOKEN = "INVALID_TOKEN"
    SESSION_ALREADY_STARTED = "SESSION_ALREADY_STARTED"
    SESSION_NOT_AVAILABLE = "SESSION_NOT_AVAILABLE"
    SESSION_ENDED = "SESSION_ENDED"
    TURN_ALREADY_ANSWERED = "TURN_ALREADY_ANSWERED"
    TURN_NOT_CURRENT = "TURN_NOT_CURRENT"
    CV_NOT_FOUND = "CV_NOT_FOUND"
    INVALID_FILE = "INVALID_FILE"
    EVALUATION_NOT_RETRYABLE = "EVALUATION_NOT_RETRYABLE"
    STT_EMPTY = "STT_EMPTY"
    STT_UNAVAILABLE = "STT_UNAVAILABLE"
    TRANSCRIPT_INVALID = "TRANSCRIPT_INVALID"
    TTS_UNAVAILABLE = "TTS_UNAVAILABLE"


class AppError(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        *,
        headers: Mapping[str, str] | None = None,
        errors: list[str] | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={
                "code": code.value,
                "message": message,
                **({"errors": errors} if errors is not None else {}),
            },
            headers=headers,
        )
        self.code = code


def invalid_credentials() -> AppError:
    """Sign-in failed: unknown email, wrong password or deactivated account. The
    answer is the same for all three, so it does not tell which accounts exist."""
    return AppError(
        status.HTTP_401_UNAUTHORIZED,
        ErrorCode.INVALID_CREDENTIALS,
        "Incorrect email or password",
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


def not_found(what: str) -> AppError:
    """Missing, or soft deleted: deleted rows are hidden unless an API says so."""
    return AppError(status.HTTP_404_NOT_FOUND, ErrorCode.NOT_FOUND, f"{what} not found")


def email_taken() -> AppError:
    return AppError(
        status.HTTP_409_CONFLICT,
        ErrorCode.EMAIL_TAKEN,
        "An active account already uses this email",
    )


def cannot_modify_self(message: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, ErrorCode.CANNOT_MODIFY_SELF, message)
