"""Bodies of the development-only AI voice demo (issue #51).

Not part of the AOI API spec: used to measure real latency, then removed or
replaced by the interview flow API.
"""

from typing import Literal

from sqlmodel import Field, SQLModel

DemoStep = Literal[
    "transcribe", "decide_follow_up", "rephrase_question", "synthesize_speech"
]


class StepTiming(SQLModel):
    step: DemoStep
    ms: int
    ok: bool
    # Error class (and provider status) when the step failed after retries.
    error: str | None = None


class DemoSpeechRequest(SQLModel):
    text: str = Field(min_length=1, max_length=1000)


class DemoSpeechResult(SQLModel):
    # None when TTS failed: the page then shows the question as text only.
    audio_base64: str | None
    mime_type: str | None
    # Who was asked to speak: "gemini", "vieneu" or "fake".
    tts_provider: str
    timing: StepTiming


class DemoTurnResult(SQLModel):
    # None when STT failed; "" when no speech was recognised.
    transcript: str | None
    # Text of the next turn; None when the answer must be re-recorded or the
    # interview is over.
    next_question: str | None
    is_follow_up: bool
    # True when rephrasing failed and the bank question is used verbatim.
    used_original_question: bool
    timings: list[StepTiming]
    total_ms: int
