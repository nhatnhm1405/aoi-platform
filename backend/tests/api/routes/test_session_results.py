import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import EvaluationStatus, InterviewTurn, SessionStatus, UserRole
from app.services.evaluation import run_evaluation
from tests.api.routes.test_evaluation import RecordingAI, completed, evaluation
from tests.api.routes.test_interview_flow import configured, rows
from tests.api.test_permissions import headers_for, make_user

ROOT = f"{settings.API_V1_STR}/sessions"


@pytest.fixture(autouse=True)
def pause_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.run_pending_evaluations", lambda _ai: None)


def test_transcript_order_and_access(client: TestClient, db: Session) -> None:
    sid, token, _ = completed(db)
    first, second = rows(db, sid)
    first.turn_no = 4
    db.add(
        InterviewTurn(
            session_id=sid,
            question_id=first.question_id,
            turn_no=5,
            question_text="Give an example",
            is_follow_up=True,
        )
    )
    db.commit()
    url = f"{ROOT}/{sid}"
    admin = headers_for(make_user(db, UserRole.admin))
    hr = headers_for(make_user(db, UserRole.hr))
    for headers in (admin, hr):
        groups = client.get(f"{url}/transcript", headers=headers).json()["groups"]
        assert [
            (g["order_no"], g["question_id"], [t["turn_no"] for t in g["turns"]])
            for g in groups
        ] == [(1, str(first.question_id), [4, 5]), (2, str(second.question_id), [2])]
        turn, follow = groups[0]["turns"]
        assert (
            turn["answer_text"] == "Persisted evidence"
            and turn["answer_mode"] == "text"
        )
        assert follow["is_follow_up"] and follow["answer_text"] is None
        assert follow["question_text"] == "Give an example"
    for path in ("transcript", "evaluation"):
        assert (
            client.get(f"{url}/{path}", headers={"X-Session-Token": token}).status_code
            == 401
        )
        assert (
            client.get(f"{ROOT}/{uuid.uuid4()}/{path}", headers=hr).status_code == 404
        )
    assert (
        client.put(
            f"{url}/decision", headers=admin, json={"decision": "pass"}
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{url}/decision",
            headers={"X-Session-Token": token},
            json={"decision": "pass"},
        ).status_code
        == 401
    )
    assert (
        client.put(
            f"{url}/decision", headers=hr, json={"decision": "pending"}
        ).status_code
        == 422
    )


def test_report(client: TestClient, db: Session) -> None:
    sid, _, generation = completed(db)
    run_evaluation(sid, generation, RecordingAI())
    for role in (UserRole.admin, UserRole.hr):
        report = client.get(
            f"{ROOT}/{sid}/evaluation", headers=headers_for(make_user(db, role))
        ).json()
        assert report["status"] == "completed" and report["answered_count"] == 1
        assert report["overall_score"] == 7.55 and report["completed_at"]
        assert "Evidence feedback" in report["feedback"]
        assert {
            (s["name"], s["weight_percent"], s["score"], s["comment"])
            for s in report["scores"]
        } == {
            ("Knowledge", 60, 8.25, "Evidence comment"),
            ("Communication", 40, 6.5, "Evidence comment"),
        }


@pytest.mark.parametrize("state", [None, "processing", "failed", "completed"])
def test_decision_and_replacement(
    client: TestClient, db: Session, state: str | None
) -> None:
    sid, _, generation = completed(db, answered=int(state is not None))
    url = f"{ROOT}/{sid}"
    if state == "failed":
        result = evaluation(db, sid)
        result.status = EvaluationStatus.failed
        result.feedback = "stale"
        db.commit()
    if state == "completed":
        run_evaluation(sid, generation, RecordingAI())
    first, second = make_user(db, UserRole.hr), make_user(db, UserRole.hr)
    if state != "completed":
        report = client.get(f"{url}/evaluation", headers=headers_for(first)).json()
        assert report == {
            "status": state,
            "scores": [],
            "feedback": None,
            "overall_score": None,
            "completed_at": None,
            "answered_count": int(state is not None),
        }
    initial = client.put(
        f"{url}/decision", headers=headers_for(first), json={"decision": "pass"}
    ).json()
    assert initial["hr_decision"] == "pass" and initial["hr_note"] is None
    assert initial["decided_by"] == str(first.id) and initial["decided_at"]
    saved = client.put(
        f"{url}/decision",
        headers=headers_for(second),
        json={"decision": "fail", "note": "More practice"},
    ).json()
    assert saved["hr_decision"] == "fail" and saved["hr_note"] == "More practice"
    assert (
        saved["decided_by"] == str(second.id)
        and saved["decided_by_name"] == second.full_name
    )
    assert saved["decided_at"] != initial["decided_at"]
    assert client.get(url, headers=headers_for(first)).json() == saved


def test_second_hr_can_clear_note_without_changing_decision(
    client: TestClient, db: Session
) -> None:
    sid, _, _ = completed(db)
    url = f"{ROOT}/{sid}/decision"
    first = make_user(db, UserRole.hr)
    second = make_user(db, UserRole.hr)
    initial = client.put(
        url, headers=headers_for(first), json={"decision": "pass", "note": "Evidence"}
    ).json()
    assert initial["hr_note"] == "Evidence"

    saved = client.put(
        url, headers=headers_for(second), json={"decision": "pass", "note": None}
    ).json()
    assert saved["hr_decision"] == "pass"
    assert saved["hr_note"] is None
    assert saved["decided_by"] == str(second.id)
    assert datetime.fromisoformat(saved["decided_at"]) > datetime.fromisoformat(
        initial["decided_at"]
    )
    assert client.get(f"{ROOT}/{sid}", headers=headers_for(first)).json() == saved


@pytest.mark.parametrize(
    "status", [s for s in SessionStatus if s != SessionStatus.completed]
)
def test_decision_requires_completed(
    client: TestClient, db: Session, status: SessionStatus
) -> None:
    session, _, _ = configured(db)
    session.status = status
    db.commit()
    response = client.put(
        f"{ROOT}/{session.id}/decision",
        headers=headers_for(make_user(db, UserRole.hr)),
        json={"decision": "fail"},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "INVALID_STATUS"
