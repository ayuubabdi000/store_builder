"""JSON logs, with secrets removed before anything is written."""

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

HIDDEN = "[hidden]"
_SECRET_NAME = re.compile(
    r"password|secret|token|api_?key|authorization|cookie|credential|_uri$", re.IGNORECASE
)
_SECRET_TEXT = [
    (re.compile(r"(\w+://)[^\s/@]+@"), rf"\1{HIDDEN}@"),  # user:password in an address
    (re.compile(r"(?i)\b(bearer|basic)\s+[\w.~+/=-]+"), rf"\1 {HIDDEN}"),
    # The private link of an order. Whoever has it sees the order (005, NFR-402).
    (re.compile(r"(/-/order/)[\w%-]+"), rf"\1{HIDDEN}"),
    (re.compile(r"\bsk-[\w-]{8,}"), HIDDEN),  # model provider keys
]
# The secrets that this program was started with. They are hidden wherever they turn up, also in the
# text of an error from another program.
_known: set[str] = set()
_STANDARD = set(vars(logging.makeLogRecord({}))) | {
    "message",
    "asctime",
    "taskName",
    "color_message",
}


def hide(*secrets: str) -> None:
    _known.update(secret for secret in secrets if len(secret) >= 8)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: HIDDEN if _SECRET_NAME.search(str(k)) else redact(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        return [redact(item) for item in value]
    if isinstance(value, bool | int | float) or value is None:
        return value
    text = str(value)
    for secret in _known:
        text = text.replace(secret, HIDDEN)
    for pattern, replacement in _SECRET_TEXT:
        text = pattern.sub(replacement, text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extra = {k: v for k, v in vars(record).items() if k not in _STANDARD}
        entry = {
            **redact(extra),
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            entry["exception"] = redact(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
