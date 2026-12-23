import uuid

from fastapi import status
from pydantic import ValidationError

from app.core.errors import AppError, ErrorCode, not_found
from app.models import Question, QuestionSource, QuestionStatus, get_datetime_utc
from app.repositories.job_position import JobPositionRepository
from app.repositories.question import QuestionFilters, QuestionRepository
from app.schemas.question import (
    QuestionCreate,
    QuestionPublic,
    QuestionsPublic,
    QuestionSuggestionsCreate,
    QuestionUpdate,
)
from app.services.ai.base import AIError, AIInvalidResponseError, AIService


class QuestionService:
    def __init__(
        self, repository: QuestionRepository, positions: JobPositionRepository
    ) -> None:
        self.repository = repository
        self.positions = positions

    def get(self, question_id: uuid.UUID, *, lock: bool = False) -> Question:
        question = self.repository.get(question_id, lock=lock)
        if question is None:
            raise not_found("Question")
        return question

    def list_page(
        self, *, skip: int, limit: int, filters: QuestionFilters
    ) -> QuestionsPublic:
        questions, count = self.repository.list_page(
            skip=skip, limit=limit, filters=filters
        )
        return QuestionsPublic(
            data=[QuestionPublic.model_validate(q) for q in questions], count=count
        )

    def check_position(self, position_id: uuid.UUID | None) -> None:
        # Closed positions may still have bank questions. Only candidates and
        # new sessions are blocked by JOB_POSITION_CLOSED in the MVP spec.
        if (
            position_id is not None
            and self.positions.get(position_id, lock=True) is None
        ):
            raise not_found("Job position")

    def create(self, data: QuestionCreate, user_id: uuid.UUID) -> Question:
        self.check_position(data.job_position_id)
        return self.repository.save(Question(**data.model_dump(), created_by=user_id))

    def suggest(
        self, data: QuestionSuggestionsCreate, user_id: uuid.UUID, ai: AIService
    ) -> list[Question]:
        position = self.positions.get(data.job_position_id)
        if position is None:
            raise not_found("Job position")
        description = (position.description or "").strip()
        if not description:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.JOB_DESCRIPTION_EMPTY,
                "Add a job description before generating questions",
            )
        try:
            suggestions = ai.suggest_questions(
                description, data.count, skill=data.skill, difficulty=data.difficulty
            )
            if len(suggestions) != data.count:
                raise AIInvalidResponseError("Unexpected question count")
            # Revalidate the whole batch before any write, including whitespace.
            validated = [
                QuestionCreate.model_validate(suggestion.model_dump())
                for suggestion in suggestions
            ]
        except (AIError, ValidationError) as exc:
            raise AppError(
                status.HTTP_502_BAD_GATEWAY,
                ErrorCode.AI_UNAVAILABLE,
                "Unable to generate questions. Please try again",
            ) from exc
        # Only acquire the position lock after the potentially slow AI call.
        # A concurrent deletion must not leave suggestions on a deleted position.
        self.check_position(data.job_position_id)
        return self.repository.save_suggestions(
            [
                Question(
                    **question.model_dump(exclude={"status", "job_position_id"}),
                    job_position_id=data.job_position_id,
                    source=QuestionSource.ai,
                    status=QuestionStatus.draft,
                    created_by=user_id,
                )
                for question in validated
            ],
            position_id=data.job_position_id,
            user_id=user_id,
            replace_drafts=data.replace_drafts,
        )

    def approve(self, question_id: uuid.UUID, user_id: uuid.UUID) -> Question:
        question = self.get(question_id, lock=True)
        if question.status != QuestionStatus.draft:
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.INVALID_STATUS,
                "Only draft questions can be approved",
            )
        question.status = QuestionStatus.active
        question.updated_by = user_id
        return self.repository.save(question)

    def update(
        self, question_id: uuid.UUID, data: QuestionUpdate, user_id: uuid.UUID
    ) -> Question:
        # Lock positions before questions, matching create and future session
        # configuration. #18 must lock questions before checking eligibility.
        values = data.model_dump(exclude_unset=True)
        if "job_position_id" in values:
            self.check_position(data.job_position_id)
        question = self.get(question_id, lock=True)
        for key, value in values.items():
            setattr(question, key, value)
        question.updated_by = user_id
        return self.repository.save(question)

    def delete(self, question_id: uuid.UUID, user_id: uuid.UUID) -> None:
        question = self.get(question_id, lock=True)
        if self.repository.is_in_use(question_id):
            raise AppError(
                status.HTTP_409_CONFLICT,
                ErrorCode.QUESTION_IN_USE,
                "Question belongs to a draft, open or in-progress interview",
            )
        question.deleted_at = get_datetime_utc()
        question.deleted_by = user_id
        question.updated_by = user_id
        self.repository.save(question)
