from collections.abc import Sequence
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from suplaper.schedule.journal import Journal
from suplaper.storage.exchange import Exchange


# Completed schedule slots remain owned by Storage rather than the application.
@dataclass(frozen=True)
class History(Journal):
    exchange: Exchange

    @override
    def history(self, name: str) -> Sequence[str]:
        return (
            self.exchange.response(
                "GET",
                "/schedule/" +
                quote(
                    name, safe=""
                ), {}
            ).strings("history")
        )

    @override
    def record(self, name: str, instant: str) -> None:
        _ = self.exchange.response(
            "PUT",
            "/schedule/" +
            quote(
                name, safe=""
            ), {"instant": instant}
        )
