from collections.abc import Sequence
from typing import Protocol

from suplaper.paper import Paper


# Unfinished articles selected for one bounded daily attempt.
class Queue(Protocol):
    def pending(self, n: int) -> Sequence[Paper]: ...
