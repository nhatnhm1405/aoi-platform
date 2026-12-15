import hashlib
import secrets
import uuid
from datetime import datetime, timedelta
from decimal import ROUND_DOWN, Decimal

from fastapi import status
from fastapi.exceptions import RequestValidationError

from app.core.config import settings
from app.core.errors import AppError, ErrorCode, not_found
from app.models import (
    Candidate,
    EvaluationStatus,
    HrDecision,
    InterviewSession,
    JobStatus,
    QuestionStatus,
    SessionCriterion,
    SessionQuestion,
    SessionStatus,
    get_datetime_utc,
)
from app.repositories.candidate import CandidateRepository
from app.repositories.interview_session import InterviewSessionRepository
from app.repositories.job_position import JobPositionRepository
from app.schemas.interview_session import (
    CriteriaSuggestions,
    CriterionSuggestion,
    SessionCandidatePublic,
    SessionCreate,
    SessionCriteriaInput,
    SessionCriterionPublic,
    SessionDetail,
    SessionLink,
    SessionListItem,
    SessionPositionPublic,
    SessionProgress,
    SessionQuestionPublic,
    SessionQuestionsInput,
    SessionsPublic,
    SessionUpdate,
)
from app.schemas.session_results import (
    CriterionResult,
    DecisionInput,
    EvaluationReport,
    SessionTranscript,
    TranscriptGroup,
    TranscriptTurn,
)


def _ends_at(session: InterviewSession) -> datetime | None:
    if session.started_at is None:
        return None
    return session.started_at + timedelta(minutes=session.duration_minutes)


class InterviewSessionService:
    def __init__(
        self,
        repository: InterviewSessionRepository,
        candidates: CandidateRepository,
        positions: JobPositionRepository,
    ) -> None:
        self.repository = repository
        self.candidates = candidates
        self.positions = positions

    def _get(self, session_id: uuid.UUID, *, write: bool = False) -> InterviewSession:
        session = self.repository.get(session_id, lock=write)
        if session is None:
            raise not_found("Interview session")
        if (
            session.status == SessionStatus.in_progress
            and session.started_at is not None
            and get_datetime_utc()
            > session.started_at
            + timedelta(
                minutes=session.duration_minutes, seconds=settings.ANSWER_GRACE_SECONDS
            )
        ):
            self.repository.complete_due(get_datetime_utc(), session_id=session_id)
            self.repository.commit()
            session = self.repository.get(session_id, lock=write)
            if session is None:
                raise not_found("Interview session")
        if (
            session.status == SessionStatus.open
            and session.available_until is not None
            and session.available_until <= get_datetime_utc()
        ):
            session = self.repository.get(session_id, lock=True)
            if session is None:
                raise not_found("Interview session")
            if (
                session.status == SessionStatus.open
                and session.available_until is not None
                and session.available_until <= get_datetime_utc()
            ):
                session.status = SessionStatus.expired
                session.updated_at = get_datetime_utc()
                session.updated_by = None
                self.repository.add(session)
                self.repository.commit()
        if write and session.status not in (SessionStatus.draft, SessionStatus.open):
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.SESSION_LOCKED,
                "Session configuration is locked",
            )
        return session

    def list_page(
        self,
        *,
        skip: int,
        limit: int,
        status: SessionStatus | None,
        job_position_id: uuid.UUID | None,
        candidate_id: uuid.UUID | None,
        hr_decision: HrDecision | None,
        evaluation_status: EvaluationStatus | None,
    ) -> SessionsPublic:
        # Expire on read, like the detail page, so the list never shows an `open`
        # session past `available_until` while waiting for the sweep (spec 5.2).
        self.repository.expire_due(get_datetime_utc())
        self.repository.commit()
        rows, count = self.repository.list_page(
            skip=skip,
            limit=limit,
            status=status,
            job_position_id=job_position_id,
            candidate_id=candidate_id,
            hr_decision=hr_decision,
            evaluation_status=evaluation_status,
        )
        return SessionsPublic(
            data=[
                SessionListItem(
                    id=row.session.id,
                    status=row.session.status,
                    candidate=SessionCandidatePublic.model_validate(row.candidate),
                    job_position=SessionPositionPublic.model_validate(row.position),
                    progress=SessionProgress(
                        answered_base=row.answered_base,
                        answered_total=row.answered_total,
                        question_count=row.session.question_count,
                    ),
                    evaluation_status=row.evaluation_status,
                    hr_decision=row.session.hr_decision,
                    started_at=row.session.started_at,
                    ends_at=_ends_at(row.session),
                    created_at=row.session.created_at,
                )
                for row in rows
            ],
            count=count,
        )

    def get(self, session_id: uuid.UUID) -> SessionDetail:
        session = self._get(session_id)
        candidate = self.repository.candidate(session.candidate_id)
        position = self.repository.position(candidate.job_position_id)
        criteria = self.repository.criteria(session_id)
        turns = self.repository.answered_turns(session_id)
        answered_base = sum(not turn.is_follow_up for turn in turns)
        evaluation = self.repository.evaluation(session_id)
        return SessionDetail(
            **session.model_dump(exclude={"candidate_id", "access_token_hash"}),
            candidate=SessionCandidatePublic.model_validate(candidate),
            job_position=SessionPositionPublic.model_validate(position),
            questions=[
                SessionQuestionPublic(
                    question_id=question.id,
                    order_no=link.order_no,
                    content=question.content,
                    skill=question.skill,
                    difficulty=question.difficulty,
                )
                for link, question in self.repository.questions(session_id)
            ],
            criteria=[SessionCriterionPublic.model_validate(item) for item in criteria],
            weight_total=float(
                sum((item.weight_percent for item in criteria), Decimal(0))
            ),
            has_link=session.access_token_hash is not None,
            ends_at=_ends_at(session),
            progress=SessionProgress(
                answered_base=answered_base,
                answered_total=len(turns),
                question_count=session.question_count,
            ),
            end_reason=(
                (
                    "all_answered"
                    if answered_base == session.question_count
                    else "time_up"
                )
                if session.status == SessionStatus.completed
                else None
            ),
            evaluation_status=evaluation.status if evaluation else None,
            decided_by_name=self.repository.decision_author(session.decided_by)
            if session.decided_by
            else None,
        )

    def transcript(self, session_id: uuid.UUID) -> SessionTranscript:
        self._get(session_id)
        groups: list[TranscriptGroup] = []
        for order, turn in self.repository.transcript(session_id):
            if not groups or groups[-1].question_id != turn.question_id:
                groups.append(
                    TranscriptGroup(
                        question_id=turn.question_id, order_no=order, turns=[]
                    )
                )
            groups[-1].turns.append(TranscriptTurn.model_validate(turn))
        return SessionTranscript(groups=groups)

    def evaluation(self, session_id: uuid.UUID) -> EvaluationReport:
        self._get(session_id)
        evaluation = self.repository.evaluation(session_id)
        answered = len(self.repository.answered_turns(session_id))
        if not evaluation or evaluation.status != EvaluationStatus.completed:
            return EvaluationReport(
                status=evaluation.status if evaluation else None,
                answered_count=answered,
                scores=[],
            )
        return EvaluationReport(
            status=evaluation.status,
            answered_count=answered,
            overall_score=float(evaluation.overall_score)
            if evaluation.overall_score is not None
            else None,
            feedback=evaluation.feedback,
            completed_at=evaluation.completed_at,
            scores=[
                CriterionResult(
                    criterion_id=c.id,
                    name=c.name,
                    weight_percent=float(c.weight_percent),
                    score=float(s.score),
                    comment=s.comment,
                )
                for c, s in self.repository.scores(session_id)
            ],
        )

    def decide(
        self, session_id: uuid.UUID, body: DecisionInput, user_id: uuid.UUID
    ) -> SessionDetail:
        session = self.repository.get(session_id, lock=True)
        if session is None:
            raise not_found("Interview session")
        if session.status != SessionStatus.completed:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.INVALID_STATUS,
                "Only completed sessions can receive a decision",
            )
        session.hr_decision = HrDecision(body.decision)
        session.hr_note = body.note
        session.decided_by = session.updated_by = user_id
        session.decided_at = session.updated_at = get_datetime_utc()
        self.repository.add(session)
        self.repository.commit()
        return self.get(session_id)

    def _lock_candidate(self, session_id: uuid.UUID) -> Candidate:
        # Lock the candidate before refreshing the session, just as Start does.
        initial = self.repository.get(session_id)
        if initial is None:
            raise not_found("Interview session")
        return self.repository.candidate(initial.candidate_id, lock=True)

    def _lock_configuration(
        self, session_id: uuid.UUID
    ) -> tuple[InterviewSession, uuid.UUID]:
        candidate = self._lock_candidate(session_id)
        session = self._get(session_id, write=True)
        return session, candidate.job_position_id

    def open_session(self, session_id: uuid.UUID, user_id: uuid.UUID) -> SessionLink:
        candidate = self._lock_candidate(session_id)
        if candidate.deleted_at is not None:
            raise not_found("Candidate")
        session = self.repository.get(session_id, lock=True)
        if session is None:
            raise not_found("Interview session")
        if session.status != SessionStatus.draft:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.INVALID_STATUS,
                "Session is not a draft",
            )
        self._require_ready(session, candidate.job_position_id)
        session.status = SessionStatus.open
        return self._issue_link(session, user_id)

    def _unusable_question_ids(
        self, position_id: uuid.UUID, question_ids: list[uuid.UUID]
    ) -> list[str]:
        self.repository.position(position_id, lock=True)
        questions = self.repository.lock_questions(question_ids)
        usable = {
            question.id
            for question in questions
            if question.deleted_at is None
            and question.status == QuestionStatus.active
            and question.job_position_id in (None, position_id)
        }
        return [str(qid) for qid in question_ids if qid not in usable]

    def _require_ready(
        self,
        session: InterviewSession,
        position_id: uuid.UUID,
        *,
        validated_question_ids: list[uuid.UUID] | None = None,
    ) -> None:
        # PUT questions has already locked and validated the replacement set.
        if validated_question_ids is None:
            question_ids = [q.id for _, q in self.repository.questions(session.id)]
            invalid = self._unusable_question_ids(position_id, question_ids)
        else:
            question_ids = validated_question_ids
            invalid = []
        errors = []
        if not question_ids:
            errors.append("At least one question is required")
        if session.question_count > len(question_ids):
            errors.append("Question count exceeds selected questions")
        if invalid:
            errors.append("Selected questions are no longer available")
        criteria = self.repository.criteria(session.id)
        if not criteria or sum(
            (c.weight_percent for c in criteria), Decimal(0)
        ) != Decimal(100):
            errors.append("Criteria weights must total 100 percent")
        if (
            session.available_until is not None
            and session.available_until <= get_datetime_utc()
        ):
            errors.append("Availability window has ended")
        if errors:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.SESSION_NOT_READY,
                "Session is not ready",
                errors=errors,
            )

    def cancel_session(
        self, session_id: uuid.UUID, user_id: uuid.UUID
    ) -> SessionDetail:
        session = self._get(session_id, write=True)
        # Keep the hash so the join page can explain why access was revoked.
        session.status = SessionStatus.cancelled
        return self._save(session, user_id)

    def reissue_link(self, session_id: uuid.UUID, user_id: uuid.UUID) -> SessionLink:
        session = self.repository.get(session_id, lock=True)
        if session is None:
            raise not_found("Interview session")
        if session.status != SessionStatus.open:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.INVALID_STATUS,
                "Session is not open",
            )
        if (
            session.available_until is not None
            and session.available_until <= get_datetime_utc()
        ):
            session.status = SessionStatus.expired
            self.repository.add(session)
            self.repository.commit()
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.INVALID_STATUS,
                "Session has expired",
            )
        return self._issue_link(session, user_id)

    def _issue_link(self, session: InterviewSession, user_id: uuid.UUID) -> SessionLink:
        token = secrets.token_urlsafe(32)
        session.access_token_hash = hashlib.sha256(token.encode()).hexdigest()
        detail = self._save(session, user_id)
        return SessionLink(
            join_url=f"{settings.FRONTEND_HOST.rstrip('/')}/join/{token}",
            session=detail,
        )

    def _save(self, session: InterviewSession, user_id: uuid.UUID) -> SessionDetail:
        session.updated_by = user_id
        session.updated_at = get_datetime_utc()
        self.repository.add(session)
        self.repository.commit()
        return self.get(session.id)

    def create(self, data: SessionCreate, user_id: uuid.UUID) -> SessionDetail:
        # Candidate update/delete also locks this row. Read the position only
        # after taking that lock, so an in-flight position change cannot race us.
        candidate = self.candidates.get(data.candidate_id, lock=True)
        if candidate is None:
            raise not_found("Candidate")
        position = self.positions.get(candidate.job_position_id, lock=True)
        if position is None:
            raise not_found("Job position")
        if position.status == JobStatus.closed:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.JOB_POSITION_CLOSED,
                "Cannot create a session for a closed position",
            )
        session = InterviewSession(**data.model_dump(), created_by=user_id)
        self.repository.add(session)
        self.repository.commit()
        return self.get(session.id)

    def update(
        self, session_id: uuid.UUID, data: SessionUpdate, user_id: uuid.UUID
    ) -> SessionDetail:
        session, position_id = self._lock_configuration(session_id)
        values = data.model_dump(exclude_unset=True)
        start = values.get("available_from", session.available_from)
        end = values.get("available_until", session.available_until)
        if start is not None and end is not None and end <= start:
            raise RequestValidationError(
                [
                    {
                        "type": "value_error",
                        "loc": ("body", "available_until"),
                        "msg": "Available until must be after available from",
                        "input": end.isoformat(),
                    }
                ]
            )
        for name, value in values.items():
            setattr(session, name, value)
        if session.status == SessionStatus.open:
            self._require_ready(session, position_id)
        return self._save(session, user_id)

    def set_questions(
        self, session_id: uuid.UUID, data: SessionQuestionsInput, user_id: uuid.UUID
    ) -> SessionDetail:
        session, position_id = self._lock_configuration(session_id)
        invalid = self._unusable_question_ids(position_id, data.question_ids)
        if invalid:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.QUESTION_NOT_USABLE,
                "Some questions are no longer available for this position",
                errors=invalid,
            )
        links = {
            link.question_id: link
            for link in self.repository.question_links(session_id)
        }
        now = get_datetime_utc()
        for old_link in links.values():
            if old_link.deleted_at is None:
                old_link.deleted_at = now
                old_link.deleted_by = user_id
                old_link.updated_by = user_id
                self.repository.add(old_link)
        # Release the partial unique order index before swaps/restores. These
        # changes remain uncommitted until the whole replacement is valid.
        self.repository.flush()
        for order, question_id in enumerate(data.question_ids, start=1):
            link = links.get(question_id)
            if link is None:
                link = SessionQuestion(
                    session_id=session_id,
                    question_id=question_id,
                    order_no=order,
                    created_by=user_id,
                )
            else:
                link.order_no = order
                link.deleted_at = None
                link.deleted_by = None
                link.updated_at = now
                link.updated_by = user_id
            self.repository.add(link)
        if session.status == SessionStatus.open:
            self._require_ready(
                session, position_id, validated_question_ids=data.question_ids
            )
        return self._save(session, user_id)

    def set_criteria(
        self, session_id: uuid.UUID, data: SessionCriteriaInput, user_id: uuid.UUID
    ) -> SessionDetail:
        session, position_id = self._lock_configuration(session_id)
        if session.status == SessionStatus.open:
            total = sum((item.weight_percent for item in data.items), Decimal(0))
            if total != Decimal(100):
                raise AppError(
                    status.HTTP_409_CONFLICT,
                    ErrorCode.WEIGHT_TOTAL_INVALID,
                    "Open session criteria must total 100 percent",
                )
        now = get_datetime_utc()
        for old_item in self.repository.criteria(session_id):
            old_item.deleted_at = now
            old_item.deleted_by = user_id
            old_item.updated_by = user_id
            self.repository.add(old_item)
        self.repository.flush()
        for item in data.items:
            self.repository.add(
                SessionCriterion(
                    **item.model_dump(), session_id=session_id, created_by=user_id
                )
            )
        if session.status == SessionStatus.open:
            self.repository.flush()
            self._require_ready(session, position_id)
        return self._save(session, user_id)

    def suggest_criteria(self, session_id: uuid.UUID) -> CriteriaSuggestions:
        self._get(session_id, write=True)
        skills = list(
            dict.fromkeys(
                question.skill for _, question in self.repository.questions(session_id)
            )
        )
        if not skills:
            return CriteriaSuggestions(items=[])
        weight = (Decimal(100) / len(skills)).quantize(
            Decimal("0.01"), rounding=ROUND_DOWN
        )
        remainder = Decimal(100) - weight * len(skills)
        return CriteriaSuggestions(
            items=[
                CriterionSuggestion(
                    name=skill,
                    weight_percent=float(weight + (remainder if index == 0 else 0)),
                )
                for index, skill in enumerate(skills)
            ]
        )
