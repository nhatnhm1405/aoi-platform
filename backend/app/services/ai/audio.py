import array
import io
import math
import re
import sys
import wave

WAV_MIME_TYPE = "audio/wav"
DEFAULT_PCM_RATE = 24000

# Speech detection on 16-bit samples, see `may_contain_speech`. Tuned to let a
# quiet speaker through: rejecting a real answer is worse than one extra call.
FRAME_MS = 30
MIN_VOICED_MS = 200  # shorter than one spoken word; a mouse click is ~50 ms
MIN_SPEECH_RMS = 150
NOISE_FACTOR = 4
MAX_SPEECH_RMS = 1000  # frames at least this loud always count as voiced


def pcm_to_wav(pcm: bytes, sample_rate: int = DEFAULT_PCM_RATE) -> bytes:
    """Wrap 16-bit mono PCM in a WAV container so browsers can play it."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return buffer.getvalue()


def pcm_rate_from_mime(mime_type: str) -> int:
    """Read the sample rate from a mime type like `audio/L16;rate=24000`."""
    match = re.search(r"rate=(\d+)", mime_type)
    return int(match.group(1)) if match else DEFAULT_PCM_RATE


def silent_wav(duration_ms: int = 200, sample_rate: int = DEFAULT_PCM_RATE) -> bytes:
    frames = sample_rate * duration_ms // 1000
    return pcm_to_wav(b"\x00\x00" * frames, sample_rate)


def may_contain_speech(audio: bytes) -> bool:
    """False only for 16-bit PCM WAV that is silent, steady noise or too short.

    Speech models invent words for such audio. A frame counts as voiced when it
    is clearly louder than the quietest part of the recording. Formats that
    cannot be read here (e.g. webm) return True: the provider decides.
    """
    try:
        with wave.open(io.BytesIO(audio)) as wav:
            if wav.getsampwidth() != 2:
                return True
            samples_per_frame = wav.getframerate() * FRAME_MS // 1000
            frame_size = samples_per_frame * wav.getnchannels()
            pcm = wav.readframes(wav.getnframes())
    except wave.Error, EOFError:
        return True
    if frame_size == 0:
        return True

    samples = array.array("h", pcm[: len(pcm) // 2 * 2])
    if sys.byteorder == "big":  # pragma: no cover
        samples.byteswap()
    levels = []
    for start in range(0, len(samples) - frame_size + 1, frame_size):
        frame = samples[start : start + frame_size]
        levels.append(math.sqrt(math.sumprod(frame, frame) / frame_size))
    if not levels:
        return False

    noise = sorted(levels)[len(levels) // 10]
    threshold = min(max(MIN_SPEECH_RMS, noise * NOISE_FACTOR), MAX_SPEECH_RMS)
    voiced = sum(level >= threshold for level in levels)
    return voiced * FRAME_MS >= MIN_VOICED_MS
