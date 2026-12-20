from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import override

from suplaper.catalog import Catalog
from suplaper.clock import Clock
from suplaper.paper import Paper
from suplaper.storage.collection import Collection
from suplaper.workflow import Workflow


# A complete, unlimited search since the persisted successful publication boundary.
@dataclass(frozen=True)
class Increment(Workflow):
    catalog: Catalog
    storage: Collection
    queries: Sequence[str]
    clock: Clock

    @override
    def run(self) -> None:
        boundary = self.clock.now()
        start = (
            datetime.fromisoformat(
                self.storage.boundary()
            ).date()
        )
        end = (
            datetime.fromisoformat(boundary)
            .date()
        )
        if start > end:
            raise ValueError("Collection boundary is later than the current date")
        candidates: dict[str, Paper] = {}
        for query in self.queries:
            for paper in self.catalog.papers(
                query, start, end
            ):
                _ = candidates.setdefault(
                    paper.identity(),
                    paper
                )
        self.storage.collect(
            list(
                candidates.values()
            ),
            boundary=boundary
        )
