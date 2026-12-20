from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import override

from suplaper.catalog import Catalog
from suplaper.paper import Paper


# Predetermined query results for local contract checks, never live-source evidence.
@dataclass(frozen=True)
class Results(Catalog):
    responses: Mapping[str, Sequence[Paper]]

    @override
    def papers(self, query: str, start: date, end: date) -> Iterable[Paper]:
        return (paper for paper in self.responses[query] if start <= paper.date() <= end)
