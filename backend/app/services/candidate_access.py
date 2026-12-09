import hashlib
from datetime import timedelta

from fastapi import status

from app.core.config import settings
from app.core.errors import AppError, ErrorCode
from app.models import InterviewSession, SessionStatus, get_datetime_utc
from app.repositories.candidate_access import CandidateAccessRepository
from app.schemas.candidate_access import (
    AccessState,
    CandidateIdentity,
    CandidatePosition,
    CandidateProgress,
    CandidateSessionAccess,
)

# Tokens are `secrets.token_urlsafe(32)` (43 characters); anything far longer
# cannot match and is rejected before hashing.
MAX_TOKEN_LENGTH = 128


def invalid_token() -> AppError:
    return AppError(
        status.HTTP_401_UNAUTHORIZED,
        ErrorCode.INVALID_TOKEN,
        "The interview link is not valid",
    )


class CandidateAccessService:
    def __init__(self, repository: CandidateAccessRepository) -> None:
        self.repository = repository

    def _find(self, token: str | None) -> InterviewSession:
        if not token or len(token) > MAX_TOKEN_LENGTH:
            raise invalid_token()
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        session = self.repository.by_token_hash(token_hash)
        # A draft has never been opened, so its link cannot exist.
        if session is None or session.status == SessionStatus.draft:
            raise invalid_token()
        return session

    def get_session(self, token: str | None) -> CandidateSessionAccess:
        session = self._find(token)
        now = get_datetime_utc()
        if (
            session.status == SessionStatus.open
            and session.available_until is not None
            and session.available_until <= now
        ):
            # Late check (API spec 5.2): do not wait for the periodic sweep.
            self.repository.expire_if_overdue(session.id, now)
            session = self._find(token)

        candidate = self.repository.candidate(session.candidate_id)
        # A deleted profile no longer grants access through its old links.
        if candidate.deleted_at is not None:
            raise invalid_token()

        base = CandidateSessionAccess(access_state=AccessState.expired, server_time=now)
        if session.status == SessionStatus.cancelled:
            base.access_state = AccessState.cancelled
            return base
        if session.status == SessionStatus.expired:
            return base

        progress = None
        if session.status in (SessionStatus.in_progress, SessionStatus.completed):
            progress = CandidateProgress(
                answered_base=self.repository.answered_base(session.id),
                question_count=session.question_count,
            )
        if session.status == SessionStatus.completed:
            base.access_state = AccessState.completed
            base.progress = progress
            return base

        if session.status == SessionStatus.open and (
            session.available_from is not None and session.available_from > now
        ):
            base.access_state = AccessState.not_yet_open
            base.available_from = session.available_from
            base.available_until = session.available_until
            return base

        position = self.repository.position(candidate.job_position_id)
        info = CandidateSessionAccess(
            access_state=AccessState.ready,
            server_time=now,
            candidate=CandidateIdentity(
                full_name=candidate.full_name, email=candidate.email
            ),
            job_position=CandidatePosition(title=position.title),
            duration_minutes=session.duration_minutes,
            question_count=session.question_count,
            require_camera=session.require_camera,
        )
        if session.status == SessionStatus.open:
            return info

        info.access_state = AccessState.in_progress
        info.progress = progress
        if session.started_at is None:
            # Starting an interview (#24) always sets started_at.
            return info
        ends_at = session.started_at + timedelta(minutes=session.duration_minutes)
        if now > ends_at + timedelta(seconds=settings.ANSWER_GRACE_SECONDS):
            # Closing the session and starting the evaluation belongs to the
            # interview flow (#24); here the candidate only learns it is over.
            base.access_state = AccessState.completed
            base.progress = progress
            return base
        info.started_at = session.started_at
        info.ends_at = ends_at
        info.remaining_seconds = max(0, int((ends_at - now).total_seconds()))
        return info
