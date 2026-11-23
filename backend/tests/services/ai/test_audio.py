"""Speech detection that keeps silent answers away from the AI provider."""

import array
import io
import math
import random
import wave

import pytest

from app.services.ai.audio import may_contain_speech, pcm_to_wav, silent_wav

RATE = 16000


def _wav(samples: list[float]) -> bytes:
    return pcm_to_wav(array.array("h", [int(s) for s in samples]).tobytes(), RATE)


def _noise(seconds: float, amplitude: float) -> list[float]:
    rng = random.Random(1)
    return [rng.gauss(0, amplitude) for _ in range(int(RATE * seconds))]


def _tone(seconds: float, amplitude: float) -> list[float]:
    return [
        amplitude * math.sin(2 * math.pi * 200 * i / RATE)
        for i in range(int(RATE * seconds))
    ]


@pytest.mark.parametrize(
    "audio",
    [
        silent_wav(1300, RATE),
        silent_wav(10, RATE),
        _wav(_noise(1.3, 30)),
        _wav(_noise(5, 200)),
        _wav([*_noise(0.5, 30), *_tone(0.06, 8000), *_noise(0.5, 30)]),
    ],
    ids=["silence", "too-short", "quiet-noise", "room-noise", "click"],
)
def test_no_speech(audio: bytes) -> None:
    assert may_contain_speech(audio) is False


@pytest.mark.parametrize(
    "audio",
    [
        _wav([*_noise(0.5, 30), *_tone(0.4, 400), *_noise(0.5, 30)]),
        _wav([*_noise(0.5, 100), *_tone(0.4, 2000), *_noise(0.5, 100)]),
        _wav(_tone(3, 3000)),
    ],
    ids=["quiet-word", "word-in-room-noise", "no-pause"],
)
def test_speech_like_audio(audio: bytes) -> None:
    assert may_contain_speech(audio) is True


def _eight_bit_wav() -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(1)
        wav.setframerate(RATE)
        wav.writeframes(bytes(RATE))
    return buffer.getvalue()


@pytest.mark.parametrize(
    "audio",
    [b"webm bytes", b"RIFF", _eight_bit_wav(), pcm_to_wav(b"\x00\x00" * 50, 10)],
    ids=["not-wav", "broken-wav", "8-bit", "odd-rate"],
)
def test_unreadable_audio_is_left_to_the_provider(audio: bytes) -> None:
    assert may_contain_speech(audio) is True
