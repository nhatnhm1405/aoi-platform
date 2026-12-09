"""Issue #25: actual HTTP transports, memory-only audio and serialized answers."""

import io
import tempfile
import wave
from collections.abc import Callable, Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlmodel import Session

from app.api.candidate_audio import MAX_AUDIO_BYTES
from app.api.deps import get_ai_service
from app.core.config import settings
from app.main import app
from app.models import AnswerMode, SessionStatus, get_datetime_utc
from app.schemas.ai import SpeechAudio, TurnText
from app.services.ai.base import AIUnavailableError
from app.services.ai.fake import FakeAIService
from tests.api.routes.test_interview_flow import configured, rows
from tests.api.routes.test_interview_flow import start as start_flow

start = cast(Callable[[TestClient, str], Response], start_flow)

URL = f"{settings.API_V1_STR}/candidate/turns"


def wav(size: int = 6400) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(b"\0" * size)
    return out.getvalue()


class VoiceAI(FakeAIService):
    calls = 0
    speech_calls = 0
    transcript = "  Recognized answer  "
    fail = ""

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        assert audio and mime_type.startswith("audio/")
        self.calls += 1
        if self.fail == "stt":
            raise AIUnavailableError("offline")
        return self.transcript

    def synthesize_speech(self, text: str) -> SpeechAudio:
        self.speech_calls += 1
        if self.fail == "tts":
            raise AIUnavailableError("offline")
        return super().synthesize_speech(text)

    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        return None


@pytest.fixture
def ai() -> Generator[VoiceAI]:
    fake = VoiceAI()
    app.dependency_overrides[get_ai_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_ai_service, None)


def voice(
    client: TestClient,
    token: str,
    turn: str,
    data: bytes | None = None,
    mime: str = "audio/wav",
) -> Response:
    return cast(
        Response,
        client.post(
            f"{URL}/{turn}/answer/voice",
            headers={"X-Session-Token": token},
            files={"audio": ("answer.wav", wav() if data is None else data, mime)},
        ),
    )


def test_voice_then_text_complete(client: TestClient, db: Session, ai: VoiceAI) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    r = voice(client, token, first["turn_id"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert r.headers["cache-control"] == "no-store"
    assert body["answered_turn"] == {
        "turn_id": first["turn_id"],
        "answer_text": "Recognized answer",
        "answer_mode": "voice",
    }
    r = client.post(
        f"{URL}/{body['next_turn']['turn_id']}/answer/text",
        headers={"X-Session-Token": token},
        json={"text": "  Typed answer  "},
    )
    assert r.status_code == 200
    assert r.json()["session_state"] == "completed" and r.json()["next_turn"] is None
    stored = rows(db, session.id)
    assert [t.answer_mode for t in stored] == [AnswerMode.voice, AnswerMode.text]
    assert stored[-1].answer_text == "Typed answer" and ai.calls == 1


@pytest.mark.parametrize(
    "text,expected", [(" ", 422), ("x" * 5001, 422), ("  " + "x" * 5000 + "  ", 200)]
)
def test_text_validation_after_trim(
    client: TestClient, db: Session, ai: VoiceAI, text: str, expected: int
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    r = client.post(
        f"{URL}/{first['turn_id']}/answer/text",
        headers={"X-Session-Token": token},
        json={"text": text},
    )
    assert r.status_code == expected
    assert r.headers["cache-control"] == "no-store"
    assert (rows(db, session.id)[0].answered_at is not None) == (expected == 200)
    assert ai.calls == 0


@pytest.mark.parametrize(
    "fail,transcript,code",
    [("stt", "answer", "STT_UNAVAILABLE"), ("", "  ", "STT_EMPTY")],
)
def test_stt_failure_leaves_turn_open_for_text(
    client: TestClient, db: Session, ai: VoiceAI, fail: str, transcript: str, code: str
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    ai.fail, ai.transcript = fail, transcript
    r = voice(client, token, first["turn_id"])
    assert r.json()["detail"]["code"] == code
    assert r.status_code == (422 if code == "STT_EMPTY" else 502)
    assert r.headers["cache-control"] == "no-store"
    assert rows(db, session.id)[0].answered_at is None
    r = client.post(
        f"{URL}/{first['turn_id']}/answer/text",
        headers={"X-Session-Token": token},
        json={"text": "Fallback answer"},
    )
    assert r.status_code == 200
    assert rows(db, session.id)[0].answer_mode == AnswerMode.text


def test_tts_binary_no_store_and_failure(
    client: TestClient, db: Session, ai: VoiceAI
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    headers = {"X-Session-Token": token}
    path = f"{URL}/{first['turn_id']}/audio"
    for _ in range(2):
        r = client.get(path, headers=headers)
        assert r.status_code == 200 and r.content.startswith(b"RIFF")
        assert (
            r.headers["content-type"] == "audio/wav"
            and r.headers["cache-control"] == "no-store"
        )
    assert ai.speech_calls == 2  # Generated per request, not stored.
    ai.fail = "tts"
    r = client.get(path, headers=headers)
    assert r.status_code == 502 and r.json()["detail"]["code"] == "TTS_UNAVAILABLE"


@pytest.mark.parametrize("kind", ["audio", "voice", "text"])
def test_token_and_turn_ownership_before_ai(
    client: TestClient, db: Session, ai: VoiceAI, kind: str
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    _, other, _ = configured(db)
    for supplied, expected in [("bad", 401), (other, 404)]:
        # Start the other session so the ownership error is observable.
        if supplied == other:
            start(client, other)
        if kind == "audio":
            r = client.get(
                f"{URL}/{first['turn_id']}/audio", headers={"X-Session-Token": supplied}
            )
        elif kind == "voice":
            r = voice(client, supplied, first["turn_id"])
        else:
            r = client.post(
                f"{URL}/{first['turn_id']}/answer/text",
                headers={"X-Session-Token": supplied},
                json={"text": "answer"},
            )
        assert r.status_code == expected, r.text
    assert ai.calls == 0 and ai.speech_calls == 0


@pytest.mark.parametrize(
    "data,mime",
    [
        (b"", "audio/wav"),
        (b"fake", "audio/wav"),
        (wav(), "text/plain"),
        (b"x" * (MAX_AUDIO_BYTES + 1), "audio/wav"),
    ],
)
def test_invalid_audio_never_calls_stt(
    client: TestClient, db: Session, ai: VoiceAI, data: bytes, mime: str
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    r = voice(client, token, first["turn_id"], data, mime)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "INVALID_FILE"
    assert ai.calls == 0


@pytest.mark.parametrize("size", [2 * 1024 * 1024, MAX_AUDIO_BYTES])
def test_audio_never_spools_even_above_starlette_default(
    client: TestClient,
    db: Session,
    ai: VoiceAI,
    monkeypatch: pytest.MonkeyPatch,
    size: int,
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()

    def forbid_disk(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Audio reached the disk")

    monkeypatch.setattr(tempfile, "TemporaryFile", forbid_disk)
    r = voice(client, token, first["turn_id"], wav(size - 44))
    assert r.status_code == 200, r.text
    assert ai.calls == 1


@pytest.mark.parametrize(
    "kind", ["missing-boundary", "wrong-field", "multiple-files", "truncated"]
)
def test_malformed_multipart(
    client: TestClient, db: Session, ai: VoiceAI, kind: str
) -> None:
    _, token, _ = configured(db)
    first = start(client, token).json()
    headers = {"X-Session-Token": token}
    path = f"{URL}/{first['turn_id']}/answer/voice"
    if kind == "missing-boundary":
        headers["Content-Type"] = "multipart/form-data; charset=utf-8"
        r = client.post(path, headers=headers, content=b"invalid")
    elif kind == "truncated":
        headers["Content-Type"] = "multipart/form-data; boundary=audio-test"
        r = client.post(
            path,
            headers=headers,
            content=b'--audio-test\r\nContent-Disposition: form-data; name="audio"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'
            + wav(),
        )
    else:
        files = [
            (
                "other" if kind == "wrong-field" else "audio",
                ("a.wav", wav(), "audio/wav"),
            )
        ]
        if kind == "multiple-files":
            files.append(("audio", ("b.wav", wav(), "audio/wav")))
        r = client.post(path, headers=headers, files=files)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "INVALID_FILE"
    assert ai.calls == 0


def test_stt_latency_does_not_invalidate_accepted_answer(
    client: TestClient, db: Session, ai: VoiceAI, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    db.refresh(session)
    assert session.started_at
    deadline = session.started_at + timedelta(minutes=session.duration_minutes)
    clock = [deadline + timedelta(seconds=29)]
    monkeypatch.setattr(
        "app.services.interview_flow.get_datetime_utc", lambda: clock[0]
    )

    def slow_stt(_audio: bytes, _mime_type: str) -> str:
        clock[0] = deadline + timedelta(seconds=45)
        return "Accepted before grace elapsed"

    monkeypatch.setattr(ai, "transcribe", slow_stt)
    r = voice(client, token, first["turn_id"])
    assert r.status_code == 200, r.text
    assert r.json()["session_state"] == "completed" and r.json()["next_turn"] is None
    assert len(rows(db, session.id)) == 1


def test_expired_answer_rejected_before_stt(
    client: TestClient, db: Session, ai: VoiceAI
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    db.refresh(session)
    session.started_at = get_datetime_utc() - timedelta(minutes=11)
    db.add(session)
    db.commit()
    r = voice(client, token, first["turn_id"])
    assert r.status_code == 409 and r.json()["detail"]["code"] == "SESSION_ENDED"
    assert ai.calls == 0 and rows(db, session.id)[0].answered_at is None
    db.refresh(session)
    assert session.status == SessionStatus.completed


def test_concurrent_voice_and_text_commit_one_answer(
    client: TestClient, db: Session, ai: VoiceAI, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, token, _ = configured(db)
    first = start(client, token).json()
    entered, release = Event(), Event()

    def stt(_audio: bytes, _mime_type: str) -> str:
        entered.set()
        assert release.wait(5)
        return "Voice won"

    monkeypatch.setattr(ai, "transcribe", stt)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first_request = pool.submit(voice, client, token, first["turn_id"])
        assert entered.wait(5)
        second_request = pool.submit(
            client.post,
            f"{URL}/{first['turn_id']}/answer/text",
            headers={"X-Session-Token": token},
            json={"text": "Text lost"},
        )
        release.set()
        assert first_request.result().status_code == 200
        r = second_request.result()
        assert (
            r.status_code == 409
            and r.json()["detail"]["code"] == "TURN_ALREADY_ANSWERED"
        )
    assert rows(db, session.id)[0].answer_text == "Voice won"
    assert len(rows(db, session.id)) == 2
