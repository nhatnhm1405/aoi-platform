"""Private CV files. Only server-generated basenames may be accessed."""

import logging
import re
import uuid
from pathlib import Path

from app.core.config import settings
from app.core.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)
MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _path(name: str) -> Path:
    path = settings.CV_STORAGE_DIR / name
    if not re.fullmatch(r"[0-9a-f]{32}\.(pdf|docx)", name) or path.is_symlink():
        raise FileNotFoundError
    return path


def discard(name: str) -> None:
    try:
        _path(name).unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not remove superseded or uncommitted CV")


def store(data: bytes, suffix: str) -> str:
    settings.CV_STORAGE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = uuid.uuid4().hex + suffix
    path = _path(name)
    file = path.open("xb")
    try:
        with file:
            file.write(data)
    except OSError:
        discard(name)
        raise
    return name


def read(name: str | None) -> tuple[bytes, str]:
    if name:
        try:
            path = _path(name)
            return path.read_bytes(), path.suffix
        except FileNotFoundError:
            pass
    raise AppError(404, ErrorCode.CV_NOT_FOUND, "CV not found")
