from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import override

from suplaper.catalog import Catalog
from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage.exchange import Exchange


# Complete Semantic Scholar searches across the Collector REST boundary.
@dataclass(frozen=True)
class Remote(Catalog):
    exchange: Exchange
    documents: Documents

    @override
    def papers(self, query: str, start: date, end: date) -> Iterable[Paper]:
        return [self.documents.paper(content.encode("utf-8")) for content in self.exchange.response(
            "POST", "/search", {
                "query": query,
                "start": start.isoformat(),
                "end": end.isoformat()
            }
        ).strings("papers")]
