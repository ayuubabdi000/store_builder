"""How busy each store is, as sums for each minute (015, FR-1422). Nothing about a person."""

from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from store_builder.core.database import HostedData


class Loads:
    def __init__(self, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._clock = clock
        self._waiting: dict[tuple[UUID, datetime], Counter[str]] = {}

    def _sums(self, store_id: UUID) -> Counter[str]:
        minute = self._clock().replace(second=0, microsecond=0)
        return self._waiting.setdefault((store_id, minute), Counter())

    def page(self, store_id: UUID, made_ms: int | None) -> None:
        """One that somebody got. `made_ms` is None for a kept one."""
        sums = self._sums(store_id)
        sums["pages"] += 1
        if made_ms is None:
            sums["kept"] += 1
        else:
            sums["made_ms"] += made_ms

    def waited(self, store_id: UUID) -> None:
        self._sums(store_id)["waited"] += 1

    async def save(self, hosted: HostedData) -> None:
        taken, self._waiting = self._waiting, {}
        while taken:
            key = next(iter(taken))
            try:
                await hosted.add_load(*key, taken[key])
            except Exception:
                for one, sums in taken.items():  # the next try adds them
                    self._waiting.setdefault(one, Counter()).update(sums)
                raise
            del taken[key]
