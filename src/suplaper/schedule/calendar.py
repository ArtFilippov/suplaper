from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import override

from suplaper.clock import Clock
from suplaper.schedule.occurrence import Occurrence


# Wall-clock slots in a configured zone; overlaps run once and gaps shift forward.
@dataclass(frozen=True)
class Calendar(Occurrence):
    weekdays: Sequence[int]
    time: time
    zone: tzinfo
    clock: Clock

    @override
    def latest(self) -> str:
        now = (
            datetime.fromisoformat(
                self.clock.now()
            ).astimezone(timezone.utc)
        )
        today = (
            now.astimezone(self.zone)
            .date()
        )
        for offset in range(8):
            day = today - timedelta(days=offset)
            slot = (
                datetime.combine(
                    day, self.time, self.zone
                ).astimezone(timezone.utc)
            )
            if day.weekday() in self.weekdays and slot <= now:
                return slot.isoformat()
        raise ValueError("Schedule has no weekday in the last week")
