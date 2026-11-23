import base64
import io
import json
import wave
from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_ai_service
from app.core.config import settings
from app.main import app
from app.schemas.ai import SpeechAudio, TurnText
from app.services.ai import AIUnavailableError
from app.services.ai.fake import FAKE_TRANSCRIPT, FakeAIService

URL = f"{settings.API_V1_STR}/dev/ai"


class _ProviderError(Exception):
    code = 503


class _ScriptedAI(FakeAIService):
    """Fake AI whose steps can fail or return chosen values."""

    def __init__(
        self,
        *,
        fail: set[str] | None = None,
        follow_up: str | None = None,
        transcript: str = FAKE_TRANSCRIPT,
    ) -> None:
        super().__init__(follow_up_question=follow_up)
        self.fail = fail or set()
        self.transcript = transcript
        self.follow_up_turns: list[TurnText] = []

    def _maybe_fail(self, step: str) -> None:
        if step in self.fail:
            raise AIUnavailableError(step) from _ProviderError()

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        self._maybe_fail("transcribe")
        return self.transcript

    def synthesize_speech(self, text: str) -> SpeechAudio:
        self._maybe_fail("synthesize_speech")
        return super().synthesize_speech(text)

    def decide_follow_up(self, base_question: str, turns: list[TurnText]) -> str | None:
        self._maybe_fail("decide_follow_up")
        self.follow_up_turns = turns
        return super().decide_follow_up(base_question, turns)

    def rephrase_question(self, question: str) -> str:
        self._maybe_fail("rephrase_question")
        return f"Rephrased: {question}"


@pytest.fixture
def use_ai() -> Generator[Any]:
    def _use(ai: FakeAIService) -> FakeAIService:
        app.dependency_overrides[get_ai_service] = lambda: ai
        return ai

    yield _use
    app.dependency_overrides.pop(get_ai_service, None)


def _turn(client: TestClient, **form: Any) -> Any:
    data = {"question": "Q1?", "base_question": "Q1?", **form}
    response = client.post(
        f"{URL}/turn",
        files={"audio": ("answer.wav", b"RIFF-audio", "audio/wav")},
        data=data,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _steps(body: Any) -> list[tuple[str, bool]]:
    return [(t["step"], t["ok"]) for t in body["timings"]]


def test_speak_returns_wav_and_timing(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI())
    body = client.post(f"{URL}/speak", json={"text": "Xin chào?"}).json()
    assert body["mime_type"] == "audio/wav"
    with wave.open(io.BytesIO(base64.b64decode(body["audio_base64"]))) as wav:
        assert wav.getnframes() > 0
    assert body["timing"]["step"] == "synthesize_speech"
    assert body["timing"]["ok"] is True
    assert body["tts_provider"] == "fake"


def test_speak_failure_keeps_text_only(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI(fail={"synthesize_speech"}))
    body = client.post(f"{URL}/speak", json={"text": "Xin chào?"}).json()
    assert body["audio_base64"] is None
    assert body["timing"]["ok"] is False
    assert body["timing"]["error"] == "AIUnavailableError (_ProviderError 503)"


def test_turn_moves_to_rephrased_next_question(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI())
    body = _turn(client, next_base_question="Q2?")
    assert body["transcript"] == FAKE_TRANSCRIPT
    assert body["next_question"] == "Rephrased: Q2?"
    assert body["is_follow_up"] is False
    assert _steps(body) == [
        ("transcribe", True),
        ("decide_follow_up", True),
        ("rephrase_question", True),
    ]
    assert body["total_ms"] >= 0


def test_turn_asks_follow_up_with_history(client: TestClient, use_ai: Any) -> None:
    ai = use_ai(_ScriptedAI(follow_up="Ví dụ cụ thể?"))
    history = [{"question_text": "Q1?", "answer_text": "Earlier answer"}]
    body = _turn(client, history=json.dumps(history), next_base_question="Q2?")
    assert body["next_question"] == "Ví dụ cụ thể?"
    assert body["is_follow_up"] is True
    assert [t.answer_text for t in ai.follow_up_turns] == [
        "Earlier answer",
        FAKE_TRANSCRIPT,
    ]


def test_turn_without_follow_up_allowance(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI(follow_up="Unused?"))
    body = _turn(client, can_follow_up="false", next_base_question="Q2?")
    assert body["next_question"] == "Rephrased: Q2?"
    assert _steps(body) == [("transcribe", True), ("rephrase_question", True)]


def test_last_turn_has_no_next_question(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI())
    body = _turn(client, next_base_question="")
    assert body["next_question"] is None
    assert _steps(body) == [("transcribe", True), ("decide_follow_up", True)]


@pytest.mark.parametrize("fail", [True, False])
def test_turn_stays_open_without_transcript(
    client: TestClient, use_ai: Any, fail: bool
) -> None:
    ai = _ScriptedAI(fail={"transcribe"}) if fail else _ScriptedAI(transcript="")
    use_ai(ai)
    body = _turn(client, next_base_question="Q2?")
    assert body["transcript"] == (None if fail else "")
    assert body["next_question"] is None
    assert _steps(body) == [("transcribe", not fail)]


def test_follow_up_failure_moves_on(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI(fail={"decide_follow_up"}, follow_up="Unused?"))
    body = _turn(client, next_base_question="Q2?")
    assert body["next_question"] == "Rephrased: Q2?"
    assert _steps(body)[1] == ("decide_follow_up", False)


def test_rephrase_failure_uses_bank_question(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI(fail={"rephrase_question"}))
    body = _turn(client, next_base_question="Q2?")
    assert body["next_question"] == "Q2?"
    assert body["used_original_question"] is True


def test_turn_rejects_empty_audio(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI())
    response = client.post(
        f"{URL}/turn",
        files={"audio": ("answer.wav", b"", "audio/wav")},
        data={"question": "Q?", "base_question": "Q?"},
    )
    assert response.status_code == 400


def test_turn_rejects_invalid_history(client: TestClient, use_ai: Any) -> None:
    use_ai(_ScriptedAI())
    response = client.post(
        f"{URL}/turn",
        files={"audio": ("answer.wav", b"RIFF", "audio/wav")},
        data={"question": "Q?", "base_question": "Q?", "history": "not json"},
    )
    assert response.status_code == 422
