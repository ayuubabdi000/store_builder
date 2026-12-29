"""Notices when a service that we use keeps failing (FR-317)."""

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast

from store_builder.mail.base import MailUnavailable
from store_builder.marketplace.base import SearchRefused, SearchUnavailable
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable

ServiceName = Literal["text", "pictures", "search", "mail", "hosting"]
MOST = 5  # failures in a row
AT_LEAST = timedelta(minutes=10)  # so that a short storm is no alarm
FORGET = timedelta(hours=24)  # if nobody has asked it since


@dataclass
class _Failures:
    first: datetime
    last: datetime
    count: int = 1


class Outside:
    """Counts failures in this program. Nothing of what was asked is kept."""

    def __init__(self, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._clock = clock
        self._failures: dict[ServiceName, _Failures] = {}

    def watch[T](self, name: ServiceName, service: T) -> T:
        """The same service, but its answers are counted."""
        return cast("T", _Watched(self, name, service))

    def good(self, name: ServiceName) -> None:
        self._failures.pop(name, None)

    def bad(self, name: ServiceName) -> None:
        now, found = self._clock(), self._failures.get(name)
        if found is None or now - found.last > FORGET:
            self._failures[name] = _Failures(now, now)
        else:
            found.last, found.count = now, found.count + 1

    def trouble(self) -> list[str]:
        now = self._clock()
        return [
            name
            for name, one in self._failures.items()
            if one.count >= MOST and one.last - one.first >= AT_LEAST and now - one.last <= FORGET
        ]


class _Watched:
    def __init__(self, outside: Outside, name: ServiceName, service: Any) -> None:
        self._outside, self._name, self._service = outside, name, service

    def __getattr__(self, attribute: str) -> Any:
        found = getattr(self._service, attribute)
        if not inspect.iscoroutinefunction(found):
            return found

        async def counted(*values: Any, **named: Any) -> Any:
            try:
                answer = await found(*values, **named)
            except (ModelUnavailable, SearchUnavailable, MailUnavailable, SearchRefused):
                self._outside.bad(self._name)
                raise
            except ModelRefused as refused:
                # A refused wish is an answer. No access, or nothing left, is trouble.
                refused_wish = refused.code == "model_refused"
                (self._outside.good if refused_wish else self._outside.bad)(self._name)
                raise
            self._outside.good(self._name)
            return answer

        return counted
