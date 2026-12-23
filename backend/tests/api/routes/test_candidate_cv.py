import uuid
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.api.candidate_cv import MAX_CV_BYTES
from app.core.config import settings
from app.models import UserRole, get_datetime_utc
from tests.api.test_permissions import headers_for, make_user
from tests.utils.candidate import make_candidate, make_position

PDF = b"%PDF-1.7 sample"
FILES = {"file": ("resume.pdf", PDF, "application/octet-stream")}
BASE = f"{settings.API_V1_STR}/candidates/"
Profile = tuple[str, dict[str, str]]


def docx(*names: str) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, "<test/>")
    return buffer.getvalue()


@pytest.fixture
def profile(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Profile:
    monkeypatch.setattr(settings, "CV_STORAGE_DIR", tmp_path)
    hr = make_user(db, UserRole.hr)
    candidate = make_candidate(db, hr, make_position(db, hr))
    return f"{BASE}{candidate.id}/cv", headers_for(hr)


def test_cv_lifecycle(
    client: TestClient,
    profile: Profile,
    tmp_path: Path,
    superuser_token_headers: dict[str, str],
) -> None:
    url, hr = profile
    missing = client.get(url, headers=hr)
    assert (
        missing.status_code == 404
        and missing.json()["detail"]["code"] == "CV_NOT_FOUND"
    )
    pdf = PDF.ljust(MAX_CV_BYTES, b" ")
    result = client.put(
        url, headers=hr, files={"file": ("../test.PDF", pdf, "text/plain")}
    )
    assert result.status_code == 200
    assert result.json()["has_cv"] and "cv_file_path" not in result.json()
    (old,) = tmp_path.iterdir()
    assert old.name == uuid.UUID(old.stem).hex + ".pdf"
    assert client.get(url, headers=hr).content == pdf
    data = docx("[Content_Types].xml", "word/document.xml")
    assert (
        client.put(url, headers=hr, files={"file": ("cv.docx", data)}).status_code
        == 200
    )
    assert not old.exists()
    (new,) = tmp_path.iterdir()
    response = client.get(url, headers=superuser_token_headers)
    assert response.content == data
    assert (
        response.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert new.name not in response.headers["content-disposition"]
    assert client.delete(url.removesuffix("/cv"), headers=hr).status_code == 204
    for response in [
        client.get(url, headers=hr),
        client.put(url, headers=hr, files=FILES),
    ]:
        assert (
            response.status_code == 404
            and response.json()["detail"]["code"] == "NOT_FOUND"
        )
    assert list(tmp_path.iterdir()) == [new]


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("cv.pdf", b""),
        ("cv.pdf", b"fake"),
        ("cv.txt", PDF),
        ("cv.docx", PDF),
        ("cv.docx", b"PK\x03\x04bad"),
        ("cv.docx", docx("word/document.xml")),
        ("cv.docx", docx("[Content_Types].xml")),
        ("cv.pdf", PDF.ljust(MAX_CV_BYTES + 1, b" ")),
        ("cv.pdf", PDF.ljust(MAX_CV_BYTES + 70000, b" ")),
    ],
    ids=[
        "empty",
        "fake",
        "extension",
        "mismatch",
        "broken",
        "missing-types",
        "missing-document",
        "over-limit",
        "over-request",
    ],
)
def test_invalid_cv(
    client: TestClient, profile: Profile, filename: str, data: bytes, tmp_path: Path
) -> None:
    url, hr = profile
    response = client.put(
        url, headers=hr, files={"file": (filename, data, "application/pdf")}
    )
    assert (
        response.status_code == 400
        and response.json()["detail"]["code"] == "INVALID_FILE"
    )
    assert not list(tmp_path.iterdir())


def test_cv_access(
    client: TestClient,
    profile: Profile,
    db: Session,
    superuser_token_headers: dict[str, str],
) -> None:
    url, hr = profile
    assert (
        client.put(url, headers=superuser_token_headers, files=FILES).status_code == 403
    )
    user = make_user(db, UserRole.hr)
    disabled = headers_for(user)
    user.deleted_at = get_datetime_utc()
    db.commit()
    for headers in [{}, {"X-Session-Token": "candidate"}, disabled]:
        assert client.get(url, headers=headers).status_code == 401
        assert client.put(url, headers=headers, files=FILES).status_code == 401
    missing = client.put(f"{BASE}{uuid.uuid4()}/cv", headers=hr, files=FILES)
    assert (
        missing.status_code == 404 and missing.json()["detail"]["code"] == "NOT_FOUND"
    )


def test_replace_failure(
    client: TestClient,
    profile: Profile,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url, hr = profile
    assert client.put(url, headers=hr, files=FILES).is_success
    (original,) = tmp_path.iterdir()
    assert (
        client.put(url, headers=hr, files={"wrong": ("cv.pdf", PDF)}).status_code == 400
    )

    def fail_commit(session: Session) -> None:
        session.flush()
        raise RuntimeError("commit failed")

    monkeypatch.setattr(Session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="commit failed"):
        client.put(url, headers=hr, files=FILES)
    assert list(tmp_path.iterdir()) == [original]
    assert client.get(url, headers=hr).content == PDF
    with monkeypatch.context() as patch:
        patch.setattr(settings, "CV_STORAGE_DIR", original)
        with pytest.raises(FileExistsError):
            client.put(url, headers=hr, files=FILES)
    original.unlink()
    response = client.get(url, headers=hr)
    assert (
        response.status_code == 404
        and response.json()["detail"]["code"] == "CV_NOT_FOUND"
    )


def test_concurrent_uploads(
    client: TestClient, profile: Profile, tmp_path: Path
) -> None:
    url, hr = profile

    def upload(data: bytes) -> int:
        return client.put(url, headers=hr, files={"file": ("cv.pdf", data)}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(upload, [PDF, PDF + b"2"])) == [200, 200]
    (current,) = tmp_path.iterdir()
    assert client.get(url, headers=hr).content == current.read_bytes()
