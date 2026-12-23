import logging
import re

# Candidate links are /join/<session token>; the token grants access to the
# interview, so it must not reach the logs.
_JOIN_TOKEN = re.compile(r"(/join/)[^/?#\s]+")


def hide_session_token(path: str) -> str:
    return _JOIN_TOKEN.sub(r"\1<hidden>", path)


class HideSessionToken(logging.Filter):
    """Hide the session token in uvicorn access log lines."""

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn.access args: (client_addr, method, full_path, http_version, status)
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            record.args = (*args[:2], hide_session_token(args[2]), *args[3:])
        return True


def install_log_filters() -> None:
    logging.getLogger("uvicorn.access").addFilter(HideSessionToken())
