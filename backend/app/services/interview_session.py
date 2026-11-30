import uuid
from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from fastapi import status
from fastapi.exceptions import RequestValidationError

from app.core.errors import AppError, ErrorCode, not_found
from app.models import (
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
    SessionPositionPublic,
    SessionProgress,
    SessionQuestionPublic,
    SessionQuestionsInput,
    SessionUpdate,
)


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
        if write and session.status not in (SessionStatus.draft, SessionStatus.open):
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.SESSION_LOCKED,
                "Session configuration is locked",
            )
        return session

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
            ends_at=(
                session.started_at + timedelta(minutes=session.duration_minutes)
                if session.started_at is not None
                else None
            ),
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
        session = self._get(session_id, write=True)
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
        return self._save(session, user_id)

    def set_questions(
        self, session_id: uuid.UUID, data: SessionQuestionsInput, user_id: uuid.UUID
    ) -> SessionDetail:
        session = self._get(session_id, write=True)
        candidate = self.repository.candidate(session.candidate_id)
        # Position before questions, as in #16 (including cross-position edits).
        self.repository.position(candidate.job_position_id, lock=True)
        questions = self.repository.lock_questions(data.question_ids)
        usable = {
            question.id
            for question in questions
            if question.deleted_at is None
            and question.status == QuestionStatus.active
            and question.job_position_id in (None, candidate.job_position_id)
        }
        invalid = [str(qid) for qid in data.question_ids if qid not in usable]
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
        return self._save(session, user_id)

    def set_criteria(
        self, session_id: uuid.UUID, data: SessionCriteriaInput, user_id: uuid.UUID
    ) -> SessionDetail:
        session = self._get(session_id, write=True)
        total = sum((item.weight_percent for item in data.items), Decimal(0))
        if session.status == SessionStatus.open and total != Decimal(100):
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
