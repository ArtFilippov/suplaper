from collections.abc import Mapping
from dataclasses import dataclass
from typing import override

from suplaper.model import Model
from suplaper.storage.exchange import Exchange


# One full text and one structured result across the ML service boundary.
@dataclass(frozen=True)
class Remote(Model):
    exchange: Exchange

    @override
    def analysis(self, text: str) -> Mapping[str, object]:
        return self.exchange.response(
            "POST", "/analysis", {"text": text}
        ).fields("result")
