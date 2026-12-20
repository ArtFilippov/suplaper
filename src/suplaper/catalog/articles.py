from collections.abc import Sequence
from dataclasses import dataclass
from typing import override

from suplaper.catalog.metadata import Metadata
from suplaper.paper import Paper


# An in-memory source catalogue for local metadata clients, never live evidence.
@dataclass(frozen=True)
class Articles(Metadata):
    papers: Sequence[Paper]

    @override
    def __call__(self, identity: str) -> Paper:
        for paper in self.papers:
            if paper.identity() == identity:
                return paper
        raise LookupError(f"Source article {identity} is absent")
