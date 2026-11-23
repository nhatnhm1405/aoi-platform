"""Development-only AI voice demo (issue #51). Registered only when
`FASTAPI_ENV=development`; not part of the AOI API spec.
"""

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import TypeAdapter, ValidationError

from app.api.deps import DevAIDemoServiceDep
from app.schemas.ai import TurnText
from app.schemas.dev_ai import DemoSpeechRequest, DemoSpeechResult, DemoTurnResult

router = APIRouter(prefix="/dev/ai", tags=["dev-ai"])

MAX_AUDIO_BYTES = 15 * 1024 * 1024  # ~4 min of 16 kHz mono WAV
_history_adapter = TypeAdapter(list[TurnText])


@router.post("/speak", response_model=DemoSpeechResult)
def speak(body: DemoSpeechRequest, demo: DevAIDemoServiceDep) -> DemoSpeechResult:
    """Text to speech for one question, with its timing."""
    return demo.speak(body.text)


@router.post("/turn", response_model=DemoTurnResult)
def turn(
    demo: DevAIDemoServiceDep,
    audio: Annotated[UploadFile, File(description="Recorded answer (WAV)")],
    question: Annotated[str, Form(description="Question the candidate heard")],
    base_question: Annotated[str, Form(description="Bank question of this turn")],
    history: Annotated[
        str, Form(description="JSON list of earlier turns of this base question")
    ] = "[]",
    is_follow_up: Annotated[bool, Form()] = False,
    can_follow_up: Annotated[bool, Form()] = True,
    next_base_question: Annotated[
        str | None, Form(description="Next bank question; empty when last")
    ] = None,
) -> DemoTurnResult:
    """STT, then follow-up decision, then rephrasing of the next question."""
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if not data or len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=400, detail="Audio is empty or too large")
    try:
        turns = _history_adapter.validate_json(history)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid history JSON")
    return demo.answer(
        audio=data,
        mime_type=audio.content_type or "audio/wav",
        question=question,
        base_question=base_question,
        history=turns,
        is_follow_up=is_follow_up,
        can_follow_up=can_follow_up,
        next_base_question=next_base_question or None,
    )
