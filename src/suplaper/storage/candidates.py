from collections.abc import Iterable
from dataclasses import dataclass
from typing import override

from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage.exchange import Exchange
from suplaper.storage.queue import Queue


# A standalone remote selection has no durable scheduled slot to advance.
@dataclass(frozen=True)
class Candidates(Queue):
    exchange: Exchange
    documents: Documents

    @override
    def pending(self, n: int) -> Iterable[Paper]:
        return (
            self.documents.paper(content.encode("utf-8"))
            for content in self.exchange.response(
                "POST", "/queue", {"n": n}
            ).strings("papers")
        )
