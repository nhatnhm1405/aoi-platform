"""Issue #111: live speech to text over WebSocket, then a signed answer."""

import time
import uuid
from collections.abc import Callable, Generator
from datetime import timedelta
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlmodel import Session
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from app.api.deps import get_ai_service
from app.api.routes import candidate_live
from app.core.config import settings
from app.main import app
from app.models import AnswerMode, get_datetime_utc
from app.services.ai.base import AIUnavailableError, LiveText, LiveTranscription
from app.services.ai.fake import FAKE_TRANSCRIPT, FakeAIService, FakeLiveTranscription
from app.services.interview_flow import (
    LIVE_TRANSCRIPT_TTL_SECONDS,
    live_transcript_valid,
    sign_live_transcript,
)
from tests.api.routes.test_interview_flow import configured, rows
from tests.api.routes.test_interview_flow import start as start_flow

start = cast(Callable[[TestClient, str], Response], start_flow)

URL = f"{settings.API_V1_STR}/candidate/turns"
CHUNK = b"\1\0" * 1600  # 100 ms of 16 kHz PCM


class BrokenLive(FakeLiveTranscription):
    async def texts(self):  # type: ignore[override]
        yield LiveText("partial words")
        raise AIUnavailableError("lost")


class LiveAI(FakeAIService):
    def __init__(self) -> None:
        super().__init__()
        self.fail = ""
        self.opened: list[LiveTranscription] = []

    async def open_live_transcription(self) -> LiveTranscription:
        if self.fail == "open":
            raise AIUnavailableError("offline")
        live = BrokenLive() if self.fail == "stream" else FakeLiveTranscription()
        self.opened.append(live)
        return live


@pytest.fixture
def ai() -> Generator[LiveAI]:
    fake = LiveAI()
    app.dependency_overrides[get_ai_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_ai_service, None)


def connect(client: TestClient, turn_id: str) -> Any:
    return client.websocket_connect(f"{URL}/{turn_id}/answer/live")


def stream(ws: WebSocketTestSession, chunks: int) -> list[dict[str, Any]]:
    """Speak `chunks` chunks, stop, and read every message up to the final."""
    assert ws.receive_json() == {"type": "ready"}
    messages: list[dict[str, Any]] = []
    for _ in range(chunks):
        ws.send_bytes(CHUNK)
        messages.append(ws.receive_json())
    ws.send_text("eof")
    messages.append(ws.receive_json())
    return messages


def post_live(
    client: TestClient, token: str, turn_id: str, text: str, signature: str
) -> Response:
    return client.post(
        f"{URL}/{turn_id}/answer/live",
        headers={"X-Session-Token": token},
        json={"text": text, "signature": signature},
    )


@pytest.mark.usefixtures("ai")
def test_live_text_then_signed_answer(
    client: TestClient,
    db: Session,
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        messages = stream(ws, 3)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1000
    assert [m["type"] for m in messages] == ["partial", "partial", "partial", "final"]
    assert messages[0]["text"] == "This"
    assert messages[2]["text"] == "This is a"
    final = messages[-1]
    assert final["text"] == FAKE_TRANSCRIPT
    # Nothing is stored before the candidate sends the answer.
    assert rows(db, session.id)[0].answered_at is None

    r = post_live(client, token, first["turn_id"], final["text"], final["signature"])
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    assert r.json()["answered_turn"] == {
        "turn_id": first["turn_id"],
        "answer_text": FAKE_TRANSCRIPT,
        "answer_mode": "voice",
    }
    stored = rows(db, session.id)
    assert stored[0].answer_mode == AnswerMode.voice
    assert stored[0].answer_text == FAKE_TRANSCRIPT
    assert len(stored) == 2 and stored[1].answered_at is None

    again = post_live(
        client, token, first["turn_id"], final["text"], final["signature"]
    )
    assert again.json()["detail"]["code"] == "TURN_ALREADY_ANSWERED"


def test_record_again_discards_the_first_text(
    client: TestClient, db: Session, ai: LiveAI
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    finals = []
    for chunks in (1, 2):
        with connect(client, first["turn_id"]) as ws:
            ws.send_json({"token": token})
            finals.append(stream(ws, chunks)[-1])
    assert rows(db, session.id)[0].answered_at is None
    r = post_live(
        client, token, first["turn_id"], finals[1]["text"], finals[1]["signature"]
    )
    assert r.status_code == 200
    assert len(ai.opened) == 2


@pytest.mark.usefixtures("ai")
@pytest.mark.parametrize(
    "change",
    ["text", "turn", "signature", "expired", "garbage"],
)
def test_changed_or_expired_transcript_is_refused(
    client: TestClient, db: Session, change: str
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    turn_id = uuid.UUID(first["turn_id"])
    text = "Câu trả lời thật"
    signature = sign_live_transcript(turn_id, text)
    if change == "text":
        text = "Câu trả lời đã sửa"
    elif change == "turn":
        signature = sign_live_transcript(uuid.uuid4(), text)
    elif change == "signature":
        signature = signature[:-1] + ("0" if signature[-1] != "0" else "1")
    elif change == "expired":
        signature = sign_live_transcript(
            turn_id, text, now=time.time() - LIVE_TRANSCRIPT_TTL_SECONDS - 1
        )
    else:
        signature = "not-a-signature"
    r = post_live(client, token, first["turn_id"], text, signature)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "TRANSCRIPT_INVALID"
    assert rows(db, session.id)[0].answered_at is None


def test_signature_round_trip() -> None:
    turn_id = uuid.uuid4()
    now = 1_000_000.0
    signature = sign_live_transcript(turn_id, "abc", now=now)
    assert live_transcript_valid(turn_id, "abc", signature, now=now)
    assert live_transcript_valid(
        turn_id, "abc", signature, now=now + LIVE_TRANSCRIPT_TTL_SECONDS
    )
    assert not live_transcript_valid(
        turn_id, "abc", signature, now=now + LIVE_TRANSCRIPT_TTL_SECONDS + 1
    )
    assert not live_transcript_valid(turn_id, "abc ", signature, now=now)


@pytest.mark.usefixtures("ai")
def test_no_speech_has_no_signature(
    client: TestClient,
    db: Session,
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        assert stream(ws, 0) == [{"type": "final", "text": ""}]


@pytest.mark.parametrize(
    "first_message,code",
    [
        ({"token": "wrong"}, "INVALID_TOKEN"),
        ({"token": ""}, "INVALID_TOKEN"),
        ({"nothing": 1}, "INVALID_TOKEN"),
        ("not json", "INVALID_TOKEN"),
    ],
)
def test_bad_token_is_refused_before_ai(
    client: TestClient, db: Session, ai: LiveAI, first_message: Any, code: str
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    with connect(client, first["turn_id"]) as ws:
        if isinstance(first_message, str):
            ws.send_text(first_message)
        else:
            ws.send_json(first_message)
        assert ws.receive_json() == {"type": "error", "code": code}
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008
    assert ai.opened == []


def test_turn_checks_match_the_answer_endpoints(
    client: TestClient, db: Session, ai: LiveAI
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    for turn_id, code in [(str(uuid.uuid4()), "NOT_FOUND")]:
        with connect(client, turn_id) as ws:
            ws.send_json({"token": token})
            assert ws.receive_json() == {"type": "error", "code": code}
    r = client.post(
        f"{URL}/{first['turn_id']}/answer/text",
        headers={"X-Session-Token": token},
        json={"text": "typed"},
    )
    assert r.status_code == 200
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        assert ws.receive_json()["code"] == "TURN_ALREADY_ANSWERED"

    session.started_at = get_datetime_utc() - timedelta(
        minutes=session.duration_minutes, seconds=settings.ANSWER_GRACE_SECONDS + 5
    )
    db.add(session)
    db.commit()
    with connect(client, r.json()["next_turn"]["turn_id"]) as ws:
        ws.send_json({"token": token})
        assert ws.receive_json()["code"] == "SESSION_ENDED"
    assert ai.opened == []


@pytest.mark.parametrize("fail", ["open", "stream"])
def test_live_failure_tells_the_browser_to_fall_back(
    client: TestClient, db: Session, ai: LiveAI, fail: str
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    ai.fail = fail
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        if fail == "stream":
            assert ws.receive_json() == {"type": "ready"}
            ws.send_bytes(CHUNK)
            assert ws.receive_json() == {"type": "partial", "text": "partial words"}
        assert ws.receive_json() == {"type": "error", "code": "STT_UNAVAILABLE"}
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1011
    assert rows(db, session.id)[0].answered_at is None


@pytest.mark.usefixtures("ai")
@pytest.mark.parametrize(
    "send,code",
    [
        (lambda ws: ws.send_bytes(b"\0" * (64 * 1024 + 1)), "FRAME_TOO_LARGE"),
        (lambda ws: ws.send_text("hello"), "BAD_MESSAGE"),
    ],
)
def test_protocol_errors(
    client: TestClient,
    db: Session,
    send: Callable[[WebSocketTestSession], None],
    code: str,
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        assert ws.receive_json() == {"type": "ready"}
        send(ws)
        assert ws.receive_json() == {"type": "error", "code": code}


@pytest.mark.usefixtures("ai")
def test_audio_is_ended_at_the_time_limit(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    monkeypatch.setattr(candidate_live, "MAX_AUDIO_SECONDS", 0.3)
    with connect(client, first["turn_id"]) as ws:
        ws.send_json({"token": token})
        assert ws.receive_json() == {"type": "ready"}
        ws.send_bytes(CHUNK)
        assert ws.receive_json()["type"] == "partial"
        # No "eof": the server ends the audio itself.
        final = ws.receive_json()
    assert final["type"] == "final" and final["text"] == FAKE_TRANSCRIPT


@pytest.mark.usefixtures("ai")
def test_live_answer_body_limits(
    client: TestClient,
    db: Session,
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    for body in (
        {"text": "", "signature": "x"},
        {"text": "x", "signature": ""},
        {"text": "x" * 20001, "signature": "x"},
    ):
        r = client.post(
            f"{URL}/{first['turn_id']}/answer/live",
            headers={"X-Session-Token": token},
            json=body,
        )
        assert r.status_code == 422
