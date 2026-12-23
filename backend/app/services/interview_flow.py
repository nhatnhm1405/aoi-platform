import hashlib
import hmac
import time
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import status

from app.core.config import settings
from app.core.errors import AppError, ErrorCode, not_found
from app.models import (
    AnswerMode,
    InterviewSession,
    InterviewTurn,
    Question,
    QuestionStatus,
    SessionStatus,
    get_datetime_utc,
)
from app.repositories.interview_flow import InterviewFlowRepository
from app.schemas.ai import SpeechAudio, TurnText
from app.schemas.candidate_access import CandidateProgress
from app.schemas.interview_flow import (
    AnsweredTurn,
    InterviewAnswerResult,
    InterviewTurnPublic,
)
from app.services.ai.base import AIError, AIService
from app.services.candidate_access import MAX_TOKEN_LENGTH, invalid_token


def flow_error(code: ErrorCode, message: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message)


# A live transcript must be sent within this time, or recorded again.
LIVE_TRANSCRIPT_TTL_SECONDS = 15 * 60


def _live_mac(turn_id: uuid.UUID, text: str, expires: int) -> str:
    message = f"aoi-live-answer\n{turn_id}\n{expires}\n{text}".encode()
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def sign_live_transcript(
    turn_id: uuid.UUID, text: str, *, now: float | None = None
) -> str:
    """Prove that the server heard `text` for this turn (issue #111).

    The browser shows the final text and sends it back only when the candidate
    submits; the signature keeps it unchanged without server-side state.
    """
    expires = int((time.time() if now is None else now) + LIVE_TRANSCRIPT_TTL_SECONDS)
    return f"{expires}.{_live_mac(turn_id, text, expires)}"


def live_transcript_valid(
    turn_id: uuid.UUID, text: str, signature: str, *, now: float | None = None
) -> bool:
    expires_text, _, mac = signature.partition(".")
    if not expires_text.isdigit() or len(expires_text) > 12:
        return False
    expires = int(expires_text)
    if expires < (time.time() if now is None else now):
        return False
    return hmac.compare_digest(mac, _live_mac(turn_id, text, expires))


def ends_at(session: InterviewSession) -> datetime:
    assert session.started_at is not None
    return session.started_at + timedelta(minutes=session.duration_minutes)


class InterviewFlowService:
    def __init__(self, repository: InterviewFlowRepository, ai: AIService) -> None:
        self.repository = repository
        self.ai = ai

    def _locked_session(self, token: str | None) -> InterviewSession:
        if not token or len(token) > MAX_TOKEN_LENGTH:
            raise invalid_token()
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        initial = self.repository.by_token_hash(token_hash)
        if initial is None or initial.status == SessionStatus.draft:
            raise invalid_token()
        # Same order as open_session: Candidate -> Session -> Position -> Questions.
        # Refresh after waiting: HR may have cancelled/reissued the link meanwhile.
        if not self.repository.lock_candidate(initial.candidate_id):
            raise invalid_token()
        session = self.repository.get(initial.id, lock=True)
        if (
            session is None
            or session.access_token_hash != token_hash
            or session.status == SessionStatus.draft
        ):
            raise invalid_token()
        return session

    def _complete(self, session: InterviewSession, at: datetime, now: datetime) -> None:
        session.status = SessionStatus.completed
        session.completed_at = at
        session.updated_at = now
        session.updated_by = None
        self.repository.add(session)
        self.repository.enqueue_evaluation(session.id, now)

    def _require_running(self, session: InterviewSession, now: datetime) -> None:
        if session.status == SessionStatus.completed:
            raise flow_error(ErrorCode.SESSION_ENDED, "The interview has ended")
        if session.status != SessionStatus.in_progress:
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "The interview is not running"
            )
        if now > ends_at(session) + timedelta(seconds=settings.ANSWER_GRACE_SECONDS):
            self._complete(session, ends_at(session), now)
            self.repository.commit()
            raise flow_error(ErrorCode.SESSION_ENDED, "The interview has ended")

    def _public(
        self, session: InterviewSession, turn: InterviewTurn, now: datetime
    ) -> InterviewTurnPublic:
        turns = self.repository.turns(session.id)
        return InterviewTurnPublic(
            turn_id=turn.id,
            turn_no=turn.turn_no,
            is_follow_up=turn.is_follow_up,
            question_text=turn.question_text,
            audio_url=f"{settings.API_V1_STR}/candidate/turns/{turn.id}/audio",
            progress=CandidateProgress(
                answered_base=sum(
                    t.answered_at is not None and not t.is_follow_up for t in turns
                ),
                question_count=session.question_count,
            ),
            ends_at=ends_at(session),
            remaining_seconds=max(0, int((ends_at(session) - now).total_seconds())),
            server_time=now,
        )

    def _rephrase(self, question: Question) -> str:
        try:
            return (
                self.ai.rephrase_question(question.content).strip() or question.content
            )
        except AIError:
            return question.content

    def start(self, token: str | None) -> InterviewTurnPublic:
        session = self._locked_session(token)
        now = get_datetime_utc()
        if session.status == SessionStatus.in_progress:
            self._require_running(session, now)
            raise flow_error(
                ErrorCode.SESSION_ALREADY_STARTED, "The interview has already started"
            )
        if session.status != SessionStatus.open:
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "The interview is not available"
            )
        if session.available_until is not None and now >= session.available_until:
            session.status = SessionStatus.expired
            session.updated_at = now
            session.updated_by = None
            self.repository.add(session)
            self.repository.commit()
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "The interview link has expired"
            )
        if session.available_from is not None and now < session.available_from:
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "The interview is not open yet"
            )
        candidate = self.repository.candidate(session.candidate_id)
        self.repository.position(candidate.job_position_id, lock=True)
        links = self.repository.questions(session.id)
        questions = self.repository.lock_questions([q.id for _, q in links])
        criteria = self.repository.criteria(session.id)
        if (
            not links
            or session.question_count > len(links)
            or [link.order_no for link, _ in links] != list(range(1, len(links) + 1))
            or len(questions) != len(links)
            or any(
                q.deleted_at is not None
                or q.status != QuestionStatus.active
                or q.job_position_id not in (None, candidate.job_position_id)
                for q in questions
            )
            or not criteria
            or sum((c.weight_percent for c in criteria), Decimal(0)) != Decimal(100)
        ):
            raise flow_error(
                ErrorCode.SESSION_NOT_READY,
                "Session configuration is not ready; contact HR",
            )
        # The timestamp is captured after acquiring all configuration locks.
        now = get_datetime_utc()
        if session.available_until is not None and now >= session.available_until:
            session.status = SessionStatus.expired
            session.updated_at = now
            session.updated_by = None
            self.repository.add(session)
            self.repository.commit()
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "The interview link has expired"
            )
        session.status = SessionStatus.in_progress
        session.started_at = now
        session.updated_at = now
        session.updated_by = None
        turn = InterviewTurn(
            session_id=session.id,
            turn_no=1,
            question_id=links[0][1].id,
            question_text=self._rephrase(links[0][1]),
            asked_at=now,
        )
        self.repository.add(session)
        self.repository.save_turn(turn)
        self.repository.commit()
        return self._public(session, turn, get_datetime_utc())

    def current_turn(self, token: str | None) -> InterviewTurnPublic:
        session = self._locked_session(token)
        now = get_datetime_utc()
        self._require_running(session, now)
        turns = self.repository.turns(session.id)
        if not turns or turns[-1].answered_at is not None:
            raise flow_error(
                ErrorCode.SESSION_NOT_AVAILABLE, "No turn is waiting for an answer"
            )
        result = self._public(session, turns[-1], now)
        self.repository.commit()
        return result

    def record_answer(
        self, token: str | None, turn_id: uuid.UUID, text: str, mode: AnswerMode
    ) -> InterviewAnswerResult:
        """Transport-independent entry point for #25's text and STT endpoints.

        Serialize answer + next turn with the session lock. AI adapters already
        bound retries/timeouts; recheck the clock after the AI call before adding
        a turn. No audio, evaluation or reconnect UI is implemented here.
        """
        text = text.strip()
        if not text:
            raise ValueError("An answer must contain text")
        if mode == AnswerMode.text and len(text) > 5000:
            raise ValueError("A text answer must contain at most 5000 characters")
        session, turns, turn, now = self._answer_context(token, turn_id)
        return self._store_answer(session, turns, turn, text, mode, now)

    def question_audio(self, token: str | None, turn_id: uuid.UUID) -> SpeechAudio:
        session = self._locked_session(token)
        turn = next(
            (t for t in self.repository.turns(session.id) if t.id == turn_id), None
        )
        if turn is None:
            raise not_found("Interview turn")
        text = turn.question_text
        self.repository.commit()  # Do not keep DB locks while synthesizing speech.
        try:
            audio = self.ai.synthesize_speech(text)
            if not audio.data:
                raise AIError("Empty speech")
            return audio
        except AIError:
            raise AppError(
                502,
                ErrorCode.TTS_UNAVAILABLE,
                "Speech is unavailable; read the question instead",
            )

    def record_voice(
        self, token: str | None, turn_id: uuid.UUID, audio: bytes, mime_type: str
    ) -> InterviewAnswerResult:
        # Validate before STT. Keep the same session lock through STT and commit:
        # concurrent answers and the expiry sweep cannot discard an accepted turn.
        session, turns, turn, accepted_at = self._answer_context(token, turn_id)
        try:
            text = self.ai.transcribe(audio, mime_type).strip()
        except AIError:
            raise AppError(
                502,
                ErrorCode.STT_UNAVAILABLE,
                "Transcription failed; answer using text",
            )
        if not text:
            raise AppError(
                422, ErrorCode.STT_EMPTY, "No speech recognized; answer using text"
            )
        return self._store_answer(
            session, turns, turn, text, AnswerMode.voice, accepted_at
        )

    def check_live_turn(self, token: str | None, turn_id: uuid.UUID) -> int:
        """Before live speech to text: the same checks as an answer.

        Returns the seconds left until the end of the grace period, the
        longest the answer may stream. Releases the session lock at once.
        """
        session, _, _, now = self._answer_context(token, turn_id)
        deadline = ends_at(session) + timedelta(seconds=settings.ANSWER_GRACE_SECONDS)
        self.repository.commit()
        return max(1, int((deadline - now).total_seconds()))

    def record_live(
        self, token: str | None, turn_id: uuid.UUID, text: str, signature: str
    ) -> InterviewAnswerResult:
        """Store the final text of the live WebSocket as a voice answer."""
        if not live_transcript_valid(turn_id, text, signature):
            raise AppError(
                422,
                ErrorCode.TRANSCRIPT_INVALID,
                "This transcript is invalid or expired; record the answer again",
            )
        text = text.strip()
        if not text:
            raise AppError(
                422, ErrorCode.STT_EMPTY, "No speech recognized; answer using text"
            )
        session, turns, turn, now = self._answer_context(token, turn_id)
        return self._store_answer(session, turns, turn, text, AnswerMode.voice, now)

    def _answer_context(
        self, token: str | None, turn_id: uuid.UUID
    ) -> tuple[InterviewSession, list[InterviewTurn], InterviewTurn, datetime]:
        session = self._locked_session(token)
        now = get_datetime_utc()
        self._require_running(session, now)
        turns = self.repository.turns(session.id)
        turn = next((t for t in turns if t.id == turn_id), None)
        if turn is None:
            raise not_found("Interview turn")
        if turn.answered_at is not None:
            raise flow_error(
                ErrorCode.TURN_ALREADY_ANSWERED, "This turn was already answered"
            )
        if turn is not turns[-1]:
            raise flow_error(ErrorCode.TURN_NOT_CURRENT, "This is not the current turn")
        return session, turns, turn, now

    def _store_answer(
        self,
        session: InterviewSession,
        turns: list[InterviewTurn],
        turn: InterviewTurn,
        text: str,
        mode: AnswerMode,
        now: datetime,
    ) -> InterviewAnswerResult:
        turn.answer_text = text
        turn.answer_mode = mode
        turn.answered_at = now
        turn.updated_at = now
        turn.updated_by = None
        self.repository.save_turn(turn)
        next_turn = None
        if get_datetime_utc() < ends_at(session):
            next_turn = self._next_turn(session, turns)
        # AI latency must never extend the interview or open a turn in grace.
        after_ai = get_datetime_utc()
        if after_ai >= ends_at(session):
            next_turn = None
            self._complete(session, ends_at(session), after_ai)
        elif next_turn is None:
            self._complete(session, after_ai, after_ai)
        else:
            next_turn.asked_at = after_ai
            self.repository.save_turn(next_turn)
            session.updated_at = after_ai
            session.updated_by = None
            self.repository.add(session)
        self.repository.commit()
        return InterviewAnswerResult(
            answered_turn=AnsweredTurn(
                turn_id=turn.id, answer_text=text, answer_mode=mode
            ),
            session_state="completed"
            if session.status == SessionStatus.completed
            else "in_progress",
            next_turn=self._public(session, next_turn, after_ai)
            if next_turn is not None
            else None,
        )

    def _next_turn(
        self, session: InterviewSession, turns: list[InterviewTurn]
    ) -> InterviewTurn | None:
        current = turns[-1]
        questions = [q for _, q in self.repository.questions(session.id)][
            : session.question_count
        ]
        base = next(q for q in questions if q.id == current.question_id)
        group = [
            t for t in turns if t.question_id == base.id and t.answered_at is not None
        ]
        fallback = False
        follow_up = None
        if sum(t.is_follow_up for t in group) < settings.INTERVIEW_MAX_FOLLOW_UPS:
            try:
                follow_up = self.ai.decide_follow_up(
                    base.content,
                    [
                        TurnText(
                            question_text=t.question_text,
                            answer_text=t.answer_text,
                            is_follow_up=t.is_follow_up,
                        )
                        for t in group
                    ],
                )
            except AIError:
                fallback = True
        if follow_up and follow_up.strip():
            return InterviewTurn(
                session_id=session.id,
                turn_no=current.turn_no + 1,
                question_id=base.id,
                is_follow_up=True,
                question_text=follow_up.strip(),
            )
        answered_base = sum(
            t.answered_at is not None and not t.is_follow_up for t in turns
        )
        if answered_base >= session.question_count:
            return None
        question = questions[answered_base]
        return InterviewTurn(
            session_id=session.id,
            turn_no=current.turn_no + 1,
            question_id=question.id,
            question_text=question.content if fallback else self._rephrase(question),
        )
