import logging

import pytest

from app.core.log_filters import HideSessionToken, hide_session_token


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/join/abc-DEF_123", "/join/<hidden>"),
        ("/join/abc?x=1", "/join/<hidden>?x=1"),
        ("/join/abc/", "/join/<hidden>/"),
        ("/prototype/join/demo", "/prototype/join/<hidden>"),
        ("/api/v1/utils/health-check/", "/api/v1/utils/health-check/"),
        ("/join", "/join"),
    ],
)
def test_hide_session_token(path: str, expected: str) -> None:
    assert hide_session_token(path) == expected


def test_access_log_record_hides_token() -> None:
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("1.2.3.4:5", "GET", "/join/secret-token", "1.1", 200),
        None,
    )
    assert HideSessionToken().filter(record)
    assert "secret-token" not in record.getMessage()
    assert "/join/<hidden>" in record.getMessage()


def test_other_records_unchanged() -> None:
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 1, "plain %s", ("x",), None
    )
    assert HideSessionToken().filter(record)
    assert record.getMessage() == "plain x"


def test_filter_installed_on_uvicorn_access() -> None:
    import app.main  # noqa: F401

    filters = logging.getLogger("uvicorn.access").filters
    assert any(isinstance(f, HideSessionToken) for f in filters)
