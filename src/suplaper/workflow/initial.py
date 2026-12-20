from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import override

from suplaper.catalog import Catalog
from suplaper.clock import Clock
from suplaper.paper import Paper
from suplaper.storage import Storage
from suplaper.workflow import Workflow


# The one-time, globally limited selection, committed only after every query succeeds.
@dataclass(frozen=True)
class Initial(Workflow):
    catalog: Catalog
    storage: Storage
    queries: Sequence[str]
    clock: Clock

    @override
    def run(self) -> None:
        if self.storage.collected():
            return
        end = datetime.fromisoformat(
            self.clock.now()
        ).date()
        start = end.replace(
            year=end.year - 3,
            day=min(
                end.day,
                monthrange(
                    end.year - 3, end.month
                )[1]
            )
        )
        candidates: dict[str, Paper] = {}
        for query in self.queries:
            for paper in self.catalog.papers(
                query, start, end
            ):
                _ = candidates.setdefault(
                    paper.identity(), paper
                )
        self.storage.collect(
            sorted(
                candidates.values(), key=lambda paper: paper.date(), reverse=True
            )[:200]
        )
