"""Bounded multipart parsing: reject oversized audio before it can spool to disk."""

from collections.abc import AsyncGenerator

from fastapi import Request
from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.core.errors import AppError, ErrorCode

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_AUDIO_BYTES + 64 * 1024


def invalid_audio() -> AppError:
    return AppError(
        400, ErrorCode.INVALID_FILE, "Provide WebM/Ogg Opus or WAV audio, up to 10 MB"
    )


class AudioParser(MultiPartParser):
    # on_part_data rejects at 10 MB, before Starlette writes a chunk. Thus this
    # spooled buffer never rolls over to a physical temporary file.
    spool_max_size = MAX_AUDIO_BYTES + 1
    audio_bytes = 0
    complete = False

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        self.audio_bytes += end - start
        if self.audio_bytes > MAX_AUDIO_BYTES:
            raise MultiPartException("Audio too large")
        super().on_part_data(data, start, end)

    def on_end(self) -> None:
        self.complete = True


async def read_audio(request: Request) -> tuple[bytes, str]:
    if (
        not request.headers.get("content-type", "")
        .lower()
        .startswith("multipart/form-data;")
    ):
        raise invalid_audio()

    async def bounded_stream() -> AsyncGenerator[bytes]:
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_REQUEST_BYTES:
                raise MultiPartException("Request too large")
            yield chunk

    parser = AudioParser(request.headers, bounded_stream(), max_files=1, max_fields=0)
    try:
        form = await parser.parse()
        audio = form.get("audio")
        if not parser.complete or len(form) != 1 or not isinstance(audio, UploadFile):
            raise invalid_audio()
        data = await audio.read(MAX_AUDIO_BYTES + 1)
        mime = (audio.content_type or "").split(";", 1)[0].lower().strip()
        valid = (
            (
                mime in ("audio/wav", "audio/x-wav", "audio/wave")
                and data.startswith(b"RIFF")
                and data[8:12] == b"WAVE"
                and len(data) >= 44
            )
            or (
                mime == "audio/webm"
                and data.startswith(b"\x1aE\xdf\xa3")
                and b"OpusHead" in data
            )
            or (
                mime == "audio/ogg" and data.startswith(b"OggS") and b"OpusHead" in data
            )
        )
        if not data or len(data) > MAX_AUDIO_BYTES or not valid:
            raise invalid_audio()
        return data, "audio/wav" if mime in ("audio/x-wav", "audio/wave") else mime
    except MultiPartException, MultipartParseError, ValueError:
        raise invalid_audio()
    finally:
        # Also close incomplete files if the client disconnects or parsing fails.
        for file in parser._files_to_close_on_error:
            file.close()
