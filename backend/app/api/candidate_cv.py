"""Limit multipart input before spooling and validate the actual CV format."""

from collections.abc import AsyncGenerator
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import Request
from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.core.errors import AppError, ErrorCode

MAX_CV_BYTES = 5 * 1024 * 1024


def invalid_cv() -> AppError:
    return AppError(
        400, ErrorCode.INVALID_FILE, "Provide a PDF or DOCX file up to 5 MB"
    )


class CVParser(MultiPartParser):
    spool_max_size = MAX_CV_BYTES + 1
    size = 0
    complete = False

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        self.size += end - start
        if self.size > MAX_CV_BYTES:
            raise MultiPartException("CV too large")
        super().on_part_data(data, start, end)

    def on_end(self) -> None:
        self.complete = True


def validate_cv(filename: str, data: bytes) -> str:
    # Browser MIME types can be missing or misleading. Match content to extension.
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf" and data.startswith(b"%PDF-"):
        return suffix
    if suffix == ".docx" and data.startswith(b"PK\x03\x04"):
        try:
            with ZipFile(BytesIO(data)) as archive:
                if {"[Content_Types].xml", "word/document.xml"}.issubset(
                    archive.namelist()
                ):
                    return suffix
        except BadZipFile, ValueError, NotImplementedError:
            pass
    raise invalid_cv()


async def read_cv(request: Request) -> tuple[bytes, str]:
    if (
        not request.headers.get("content-type", "")
        .lower()
        .startswith("multipart/form-data;")
    ):
        raise invalid_cv()

    async def bounded_stream() -> AsyncGenerator[bytes]:
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_CV_BYTES + 64 * 1024:
                raise MultiPartException("Request too large")
            yield chunk

    parser = CVParser(request.headers, bounded_stream(), max_files=1, max_fields=0)
    try:
        form = await parser.parse()
        file = form.get("file")
        if not parser.complete or len(form) != 1 or not isinstance(file, UploadFile):
            raise invalid_cv()
        data = await file.read(MAX_CV_BYTES + 1)
        return data, validate_cv(file.filename or "", data)
    except MultiPartException, MultipartParseError, ValueError:
        raise invalid_cv()
    finally:
        for part in parser._files_to_close_on_error:
            part.close()
