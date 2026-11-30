import io
import uuid
import wave
from decimal import Decimal

from app.schemas.ai import EvaluationCriterion, TurnText
from app.services.ai.base import ensure_complete_evaluation
from app.services.ai.fake import FAKE_SCORE, FAKE_TRANSCRIPT, FakeAIService


def test_transcribe_returns_fixed_text_or_empty() -> None:
    ai = FakeAIService()
    assert ai.transcribe(b"audio", "audio/webm") == FAKE_TRANSCRIPT
    assert ai.transcribe(b"", "audio/webm") == ""


def test_synthesize_speech_returns_playable_wav() -> None:
    audio = FakeAIService().synthesize_speech("Hello?")
    assert audio.mime_type == "audio/wav"
    with wave.open(io.BytesIO(audio.data)) as wav:
        assert wav.getnchannels() == 1
        assert wav.getnframes() > 0


def test_suggest_questions_returns_count() -> None:
    questions = FakeAIService().suggest_questions("Java developer", 3)
    assert len(questions) == 3
    assert all(q.difficulty == "medium" for q in questions)


def test_rephrase_keeps_question() -> None:
    assert FakeAIService().rephrase_question("Why Java?") == "Why Java?"


def test_suggest_questions_respects_preferences() -> None:
    questions = FakeAIService().suggest_questions(
        "JD", 2, skill="SQL", difficulty="hard"
    )
    assert len(questions) == 2
    assert all(q.skill == "SQL" and q.difficulty == "hard" for q in questions)


def test_no_follow_up_by_default() -> None:
    turns = [TurnText(question_text="Q", answer_text="A")]
    assert FakeAIService().decide_follow_up("Q", turns) is None


def test_configured_follow_up_is_asked_once() -> None:
    ai = FakeAIService(follow_up_question="Can you give an example?")
    first = [TurnText(question_text="Q", answer_text="A")]
    assert ai.decide_follow_up("Q", first) == "Can you give an example?"
    after = [
        *first,
        TurnText(question_text="Example?", answer_text="B", is_follow_up=True),
    ]
    assert ai.decide_follow_up("Q", after) is None


def test_evaluate_scores_every_criterion() -> None:
    criteria = [
        EvaluationCriterion(
            criterion_id=uuid.uuid4(), name=name, weight_percent=Decimal(50)
        )
        for name in ("Java", "Communication")
    ]
    result = FakeAIService().evaluate(
        [TurnText(question_text="Q", answer_text="A")], criteria
    )
    assert ensure_complete_evaluation(result, criteria) is result
    assert {s.score for s in result.scores} == {FAKE_SCORE}
