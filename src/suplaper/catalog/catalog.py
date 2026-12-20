from collections.abc import Iterable
from datetime import date
from typing import Protocol

from suplaper.paper import Paper


# Article discovery across every source page in an inclusive publication-date window.
class Catalog(Protocol):
    def papers(self, query: str, start: date, end: date) -> Iterable[Paper]: ...
