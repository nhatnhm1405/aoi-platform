"""Durable evaluation intent, bounded AI calls and atomic result replacement."""

import logging
import uuid
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Engine
from sqlmodel import Session

from app.core.db import engine
from app.core.errors import AppError, ErrorCode, not_found
from app.models import EvaluationStatus, SessionStatus, get_datetime_utc
from app.repositories.evaluation import EvaluationRepository, evaluation_lock
from app.schemas.ai import EvaluationResult
from app.services.ai.base import (
    AIInvalidResponseError,
    AIService,
    ensure_complete_evaluation,
)

logger = logging.getLogger(__name__)


class EvaluationService:
    def __init__(self, repository: EvaluationRepository) -> None:
        self.repository = repository

    def retry(self, session_id: uuid.UUID, hr_id: uuid.UUID) -> None:
        interview = self.repository.interview(session_id, lock=True)
        if interview is None:
            raise not_found("Interview session")
        evaluation = self.repository.get(session_id, lock=True)
        if (
            interview.status != SessionStatus.completed
            or evaluation is None
            or evaluation.status != EvaluationStatus.failed
        ):
            raise AppError(
                409,
                ErrorCode.EVALUATION_NOT_RETRYABLE,
                "Only failed evaluations can be retried",
            )
        evaluation.status = EvaluationStatus.processing
        evaluation.overall_score = None
        evaluation.feedback = None
        evaluation.completed_at = None
        evaluation.updated_at = max(
            get_datetime_utc(), evaluation.updated_at + timedelta(microseconds=1)
        )
        evaluation.updated_by = hr_id
        generation = evaluation.updated_at
        self.repository.save(evaluation)
        self.repository.clear_scores(session_id)
        self.repository.commit()
        self.repository.dispatch(session_id, generation)

    def evaluate(
        self, session_id: uuid.UUID, generation: datetime, ai: AIService
    ) -> None:
        evaluation = self.repository.get(session_id, lock=True)
        if (
            evaluation is None
            or evaluation.status != EvaluationStatus.processing
            or evaluation.updated_at != generation
        ):
            return
        try:
            inputs = self.repository.inputs(session_id)
            if inputs is None:
                raise AIInvalidResponseError("Interview is not completed")
            criteria = inputs.criteria
            if not criteria or sum(c.weight_percent for c in criteria) != Decimal(100):
                raise AIInvalidResponseError("Invalid evaluation criteria")
            if inputs.answered_total == 0:
                raise AIInvalidResponseError("Transcript has no answers")
            # Release row locks and the read transaction before the remote call.
            self.repository.commit()
            raw = ai.evaluate(
                inputs.turns, criteria, job_description=inputs.job_description
            )
            result = ensure_complete_evaluation(
                EvaluationResult.model_validate(raw.model_dump()), criteria
            )
            weights = {c.criterion_id: c.weight_percent for c in criteria}
            total = sum(
                (
                    s.score * weights[s.criterion_id] / Decimal(100)
                    for s in result.scores
                ),
                Decimal(0),
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            feedback = result.feedback.strip()
            unanswered = sum(t.answer_text is None for t in inputs.turns)
            if inputs.answered_base < inputs.question_count or unanswered:
                feedback += (
                    f"\nMissing interview data: {inputs.answered_base}/{inputs.question_count} "
                    f"base questions answered; {unanswered} recorded turns unanswered. "
                    "Conclusions are limited to available evidence."
                )
            evaluation = self.repository.get(session_id, lock=True)
            if (
                evaluation is None
                or evaluation.status != EvaluationStatus.processing
                or evaluation.updated_at != generation
            ):
                return
            self.repository.replace_scores(session_id, result.scores)
            now = get_datetime_utc()
            evaluation.status = EvaluationStatus.completed
            evaluation.overall_score = total
            evaluation.feedback = feedback
            evaluation.completed_at = now
            evaluation.updated_at = now
            self.repository.save(evaluation)
            self.repository.commit()
        except Exception as exc:
            self.repository.rollback()
            # Provider exceptions may contain prompts/PII; log only their type.
            logger.warning(
                "Evaluation failed session=%s error_type=%s",
                session_id,
                type(exc).__name__,
            )
            evaluation = self.repository.get(session_id, lock=True)
            if (
                evaluation is not None
                and evaluation.status == EvaluationStatus.processing
                and evaluation.updated_at == generation
            ):
                self.repository.clear_scores(session_id)
                evaluation.status = EvaluationStatus.failed
                evaluation.overall_score = None
                evaluation.feedback = None
                evaluation.completed_at = None
                evaluation.updated_at = get_datetime_utc()
                self.repository.save(evaluation)
                self.repository.commit()


def run_evaluation(
    session_id: uuid.UUID,
    generation: datetime,
    ai: AIService,
    database_engine: Engine = engine,
) -> None:
    try:
        with evaluation_lock(database_engine, session_id) as db:
            if db is not None:
                EvaluationService(EvaluationRepository(db)).evaluate(
                    session_id, generation, ai
                )
    except Exception as exc:
        logger.warning(
            "Evaluation worker failed session=%s error_type=%s",
            session_id,
            type(exc).__name__,
        )


def run_pending_evaluations(ai: AIService, database_engine: Engine = engine) -> None:
    with Session(database_engine) as db:
        pending = EvaluationRepository(db).pending()
    for session_id, generation in pending:
        run_evaluation(session_id, generation, ai, database_engine)


def recover_processing_evaluations(database_engine: Engine = engine) -> None:
    """Fail abandoned jobs on startup, skipping workers live in another process."""
    with Session(database_engine) as db:
        pending = EvaluationRepository(db).pending()
    for session_id, generation in pending:
        with evaluation_lock(database_engine, session_id) as db:
            if db is None:
                continue
            evaluation = EvaluationRepository(db).get(session_id, lock=True)
            if (
                evaluation is not None
                and evaluation.status == EvaluationStatus.processing
                and evaluation.updated_at == generation
            ):
                EvaluationRepository(db).clear_scores(session_id)
                evaluation.status = EvaluationStatus.failed
                evaluation.overall_score = None
                evaluation.feedback = None
                evaluation.completed_at = None
                evaluation.updated_at = get_datetime_utc()
                EvaluationRepository(db).save(evaluation)
                EvaluationRepository(db).commit()
