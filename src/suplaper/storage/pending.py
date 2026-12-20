from collections.abc import Iterable
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage.exchange import Exchange
from suplaper.storage.queue import Queue


# A remote slot advances only after the consumer finishes its current article.
@dataclass(frozen=True)
class Pending(Queue):
    exchange: Exchange
    documents: Documents
    slot: str

    @override
    def pending(self, n: int) -> Iterable[Paper]:
        while True:
            contents = (
                self.exchange.response(
                    "POST",
                    "/slots/" +
                    quote(
                        self.slot, safe=""
                    ), {"n": n}
                ).strings("papers")
            )
            for content in contents:
                yield self.documents.paper(
                    content.encode("utf-8")
                )
            if not contents:
                break
