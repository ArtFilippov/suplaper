from collections.abc import Iterable
from typing import Protocol

from suplaper.paper import Paper


# A bounded selection; iteration may durably claim each attempt before yielding it.
# Consumers finish each article before advancing, and exhaust the selection.
class Queue(Protocol):
    def pending(self, n: int) -> Iterable[Paper]: ...
