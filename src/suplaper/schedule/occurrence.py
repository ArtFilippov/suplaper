from typing import Protocol


# The latest scheduled instant, expressed in UTC for unambiguous comparison.
class Occurrence(Protocol):
    def latest(self) -> str: ...
