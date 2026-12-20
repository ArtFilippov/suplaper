from collections.abc import Sequence
from typing import Protocol


# Durable successful occurrences prevent duplicate daily portions after restart.
class Journal(Protocol):
    def history(self, name: str) -> Sequence[str]: ...

    def record(self, name: str, instant: str) -> None: ...
