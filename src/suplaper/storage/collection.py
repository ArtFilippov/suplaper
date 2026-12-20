from collections.abc import Sequence
from typing import Protocol

from suplaper.paper import Paper


# An atomic collection and the publication-date boundary of its last success.
class Collection(Protocol):
    def collected(self) -> bool: ...

    def boundary(self) -> str: ...

    def collect(self, papers: Sequence[Paper], *, boundary: str) -> None: ...
