from dataclasses import dataclass
from typing import override

from suplaper.paper import Paper
from suplaper.storage.exchange import Exchange
from suplaper.text import Text


# Text preparation belongs wholly to the remote Collector, including abstract fallback.
@dataclass(frozen=True)
class Remote(Text):
    exchange: Exchange

    @override
    def content(self, paper: Paper) -> str:
        return self.exchange.response(
            "POST", "/text", {"metadata": paper.metadata()}
        ).text("text")
