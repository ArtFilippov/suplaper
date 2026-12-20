from typing import Protocol


# Publication instants in a consistent, sortable representation.
class Clock(Protocol):
    def now(self) -> str: ...
