from collections.abc import Sequence
from dataclasses import dataclass
from typing import override

from suplaper.paper import Paper
from suplaper.storage.collection import Collection
from suplaper.storage.exchange import Exchange


# A collection and its boundary committed atomically by remote Storage.
@dataclass(frozen=True)
class Harvested(Collection):
    exchange: Exchange

    @override
    def collected(self) -> bool:
        return (
            self.exchange.response(
                "GET", "/collection", {}
            ).flag("collected")
        )

    @override
    def boundary(self) -> str:
        return (
            self.exchange.response(
                "GET", "/boundary", {}
            ).text("boundary")
        )

    @override
    def collect(self, papers: Sequence[Paper], *, boundary: str) -> None:
        _ = self.exchange.response(
            "PUT", "/collection",
            {
                "papers": [paper.metadata() for paper in papers],
                "boundary": boundary
            }
        )
