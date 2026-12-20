from dataclasses import dataclass
from typing import override

from suplaper.clock import Clock


# A declared observation time, independent of the wall clock.
@dataclass(frozen=True)
class Moment(Clock):
    instant: str

    @override
    def now(self) -> str:
        return self.instant
