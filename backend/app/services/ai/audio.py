import io
import re
import wave

WAV_MIME_TYPE = "audio/wav"
DEFAULT_PCM_RATE = 24000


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
