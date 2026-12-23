import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event

import pytest
from sqlmodel import Session

from app.core.db import engine
from app.core.errors import AppError
from app.models import HrDecision, JobStatus, SessionStatus, UserRole, get_datetime_utc
from app.repositories.candidate import CandidateRepository
from app.repositories.job_position import JobPositionRepository
from app.schemas.candidate import CandidateCreate, CandidateStatus, CandidateUpdate
from app.services.candidate import CandidateService
from tests.api.test_permissions import make_user
from tests.utils.candidate import make_candidate, make_position, make_session


def service(db: Session) -> CandidateService:
    return CandidateService(CandidateRepository(db), JobPositionRepository(db))


@pytest.mark.parametrize(
    ("sessions", "expected"),
    [
        ([], "new"),
        ([(SessionStatus.draft, HrDecision.pending, False)], "new"),
        ([(SessionStatus.cancelled, HrDecision.pending, False)], "new"),
        ([(SessionStatus.expired, HrDecision.pending, False)], "new"),
        ([(SessionStatus.open, HrDecision.pending, False)], "interviewing"),
        ([(SessionStatus.in_progress, HrDecision.pending, False)], "interviewing"),
        ([(SessionStatus.completed, HrDecision.pending, False)], "awaiting_decision"),
        ([(SessionStatus.completed, HrDecision.pass_, False)], "passed"),
        ([(SessionStatus.completed, HrDecision.fail, False)], "failed"),
        (
            [
                (SessionStatus.completed, HrDecision.pass_, False),
                (SessionStatus.completed, HrDecision.fail, False),
            ],
            "failed",
        ),
        (
            [
                (SessionStatus.completed, HrDecision.fail, False),
                (SessionStatus.completed, HrDecision.pending, False),
            ],
            "awaiting_decision",
        ),
        (
            [
                (SessionStatus.completed, HrDecision.pass_, False),
                (SessionStatus.draft, HrDecision.pending, False),
            ],
            "passed",
        ),
        (
            [
                (SessionStatus.open, HrDecision.pending, False),
                (SessionStatus.completed, HrDecision.pass_, False),
            ],
            "interviewing",
        ),
        (
            [
                (SessionStatus.completed, HrDecision.pass_, False),
                (SessionStatus.open, HrDecision.pending, True),
            ],
            "passed",
        ),
        ([(SessionStatus.completed, HrDecision.fail, True)], "new"),
    ],
)
def test_derived_status_and_filter(
    db: Session, sessions: list[tuple[SessionStatus, HrDecision, bool]], expected: str
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    now = get_datetime_utc()
    for index, (state, decision, deleted) in enumerate(sessions):
        make_session(
            db,
            candidate,
            status=state,
            decision=decision,
            completed_at=now + timedelta(seconds=index)
            if state == SessionStatus.completed
            else None,
            deleted=deleted,
        )
    api = service(db)
    detail = api.get(candidate.id)
    assert detail.status == expected
    assert len(detail.sessions) == sum(not deleted for _, _, deleted in sessions)
    states: tuple[CandidateStatus, ...] = (
        "new",
        "interviewing",
        "awaiting_decision",
        "passed",
        "failed",
    )
    for candidate_state in states:
        result = api.list_page(
            skip=0,
            limit=50,
            job_position_id=position.id,
            status=candidate_state,
            q=None,
        )
        assert result.count == (1 if candidate_state == expected else 0)
        assert len(result.data) == result.count
        if result.data:
            assert result.data[0].status == expected


def test_latest_completed_uses_completion_time(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    now = get_datetime_utc()
    # Created first, completed last: its decision must win.
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.pass_,
        completed_at=now,
    )
    make_session(
        db,
        candidate,
        status=SessionStatus.completed,
        decision=HrDecision.fail,
        completed_at=now - timedelta(hours=1),
    )
    assert service(db).get(candidate.id).status == "passed"


def test_deleted_sessions_do_not_block_changes_and_cv_path_is_private(
    db: Session,
) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    candidate = make_candidate(db, hr, position)
    candidate.cv_file_path = "private/candidate.docx"
    db.add(candidate)
    db.commit()
    make_session(db, candidate, status=SessionStatus.open, deleted=True)
    api = service(db)
    public = api.get(candidate.id)
    assert public.has_cv and "cv_file_path" not in public.model_dump()
    other = make_position(db, hr)
    assert (
        api.update(
            candidate.id, CandidateUpdate(job_position_id=other.id), hr.id
        ).job_position_id
        == other.id
    )
    api.delete(candidate.id, hr.id)


def test_concurrent_duplicate_requests(db: Session) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    user_id, position_id = hr.id, position.id
    email = f"{uuid.uuid4()}@example.com"
    barrier = Barrier(2)

    def create(upper: bool) -> str:
        with Session(engine) as connection:
            barrier.wait(timeout=10)
            try:
                service(connection).create(
                    CandidateCreate(
                        full_name="Concurrent",
                        email=email.upper() if upper else email,
                        job_position_id=position_id,
                    ),
                    user_id,
                )
                return "created"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(create, [False, True]))
    assert sorted(outcomes) == ["CANDIDATE_DUPLICATE", "created"]


@pytest.mark.parametrize("deleted", [False, True])
def test_create_waits_for_position_change(db: Session, deleted: bool) -> None:
    hr = make_user(db, UserRole.hr)
    position = make_position(db, hr)
    user_id, position_id = hr.id, position.id
    ready = Event()

    def create() -> str:
        with Session(engine) as connection:
            # Prime the identity map before the other transaction changes the row.
            cached = JobPositionRepository(connection).get(position_id)
            assert cached is not None
            ready.set()
            try:
                service(connection).create(
                    CandidateCreate(
                        full_name="Waiting",
                        email=f"{uuid.uuid4()}@example.com",
                        job_position_id=position_id,
                    ),
                    user_id,
                )
                return "created"
            except AppError as error:
                assert isinstance(error.detail, dict)
                return str(error.detail["code"])

    with Session(engine) as writer, ThreadPoolExecutor(max_workers=1) as executor:
        locked = JobPositionRepository(writer).get(position_id, lock=True)
        assert locked is not None
        result = executor.submit(create)
        assert ready.wait(timeout=10)
        if deleted:
            locked.deleted_at = get_datetime_utc()
        else:
            locked.status = JobStatus.closed
        writer.add(locked)
        writer.commit()
        assert result.result(timeout=10) == (
            "NOT_FOUND" if deleted else "JOB_POSITION_CLOSED"
        )
