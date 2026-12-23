import json
import logging
import sys

from store_builder.core.logging import JsonFormatter


def write(message: str, **extra: object) -> dict:
    record = logging.makeLogRecord({"msg": message, "levelname": "INFO", "name": "t", **extra})
    return json.loads(JsonFormatter().format(record))


def test_secret_fields_are_hidden_at_any_depth() -> None:
    entry = write("x", request={"user": "a", "headers": [{"Authorization": "abc"}]}, api_key="k1")
    assert entry["request"] == {"user": "a", "headers": [{"Authorization": "[hidden]"}]}
    assert entry["api_key"] == "[hidden]"


def test_secrets_inside_text_are_hidden() -> None:
    text = write("mongodb://bob:hunter2@db/x Bearer abc.def sk-or-v1-0123456789")["message"]
    assert text == "mongodb://[hidden]@db/x Bearer [hidden] [hidden]"


def test_secrets_in_exceptions_are_hidden() -> None:
    try:
        raise ValueError("mongodb://bob:hunter2@db")
    except ValueError:
        entry = write("failed", exc_info=sys.exc_info())
    assert "ValueError" in entry["exception"]
    assert "hunter2" not in entry["exception"]


def test_extra_fields_cannot_replace_the_standard_ones() -> None:
    assert write("real", level="fake")["level"] == "info"
