"""Development-only AI voice demo (issue #51): one interview turn, timed.

Follows the fallbacks of the API spec so the demo shows what a candidate
would wait for: STT failure asks for a re-record; follow-up failure skips the
follow-up; rephrasing failure uses the bank question verbatim (#24).
"""

import base64
import time
from collections.abc import Callable

from app.schemas.ai import TurnText
from app.schemas.dev_ai import DemoSpeechResult, DemoStep, DemoTurnResult, StepTiming
from app.services.ai import AIError, AIService


def _describe(exc: AIError) -> str:
    cause = exc.__cause__
    if cause is None:
        return type(exc).__name__
    code = getattr(cause, "code", None)
    detail = f"{type(cause).__name__} {code}" if code else type(cause).__name__
    return f"{type(exc).__name__} ({detail})"


def _timed[T](
    step: DemoStep, call: Callable[[], T], timings: list[StepTiming]
) -> T | None:
    started = time.perf_counter()
    try:
        result = call()
    except AIError as exc:
        timings.append(
            StepTiming(step=step, ms=_ms(started), ok=False, error=_describe(exc))
        )
        return None
    timings.append(StepTiming(step=step, ms=_ms(started), ok=True))
    return result


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


class DevAIDemoService:
    def __init__(self, ai: AIService) -> None:
        self.ai = ai

    def speak(self, text: str) -> DemoSpeechResult:
        timings: list[StepTiming] = []
        audio = _timed(
            "synthesize_speech", lambda: self.ai.synthesize_speech(text), timings
        )
        return DemoSpeechResult(
            audio_base64=base64.b64encode(audio.data).decode() if audio else None,
            mime_type=audio.mime_type if audio else None,
            tts_provider=self.ai.tts_provider,
            timing=timings[0],
        )

    def answer(
        self,
        *,
        audio: bytes,
        mime_type: str,
        question: str,
        base_question: str,
        history: list[TurnText],
        is_follow_up: bool,
        can_follow_up: bool,
        next_base_question: str | None,
    ) -> DemoTurnResult:
        started = time.perf_counter()
        timings: list[StepTiming] = []

        def result(
            transcript: str | None,
            next_question: str | None = None,
            *,
            follow_up: bool = False,
            used_original: bool = False,
        ) -> DemoTurnResult:
            return DemoTurnResult(
                transcript=transcript,
                next_question=next_question,
                is_follow_up=follow_up,
                used_original_question=used_original,
                timings=timings,
                total_ms=_ms(started),
            )

        transcript = _timed(
            "transcribe", lambda: self.ai.transcribe(audio, mime_type), timings
        )
        if not transcript:
            # STT failed (None) or heard nothing (""): the turn stays open.
            return result(transcript)

        if can_follow_up:
            turns = [
                *history,
                TurnText(
                    question_text=question,
                    answer_text=transcript,
                    is_follow_up=is_follow_up,
                ),
            ]
            follow_up = _timed(
                "decide_follow_up",
                lambda: self.ai.decide_follow_up(base_question, turns),
                timings,
            )
            if follow_up:
                return result(transcript, follow_up, follow_up=True)

        if next_base_question is None:
            return result(transcript)
        next_text = next_base_question  # narrowed copy for the lambda
        rephrased = _timed(
            "rephrase_question",
            lambda: self.ai.rephrase_question(next_text),
            timings,
        )
        if rephrased is None:
            return result(transcript, next_text, used_original=True)
        return result(transcript, rephrased)
