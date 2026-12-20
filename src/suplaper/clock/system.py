from dataclasses import dataclass
from datetime import datetime, tzinfo
from typing import override

from suplaper.clock import Clock


# System time in the overview's chosen time zone.
@dataclass(frozen=True)
class System(Clock):
    zone: tzinfo

    @override
    def now(self) -> str:
        return (
            datetime.now(self.zone)
            .isoformat(timespec="microseconds")
        )
