from collections.abc import Mapping
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from suplaper.storage.overview import Overview
from suplaper.storage.exchange import Exchange


# Browser edits and tombstones use the same remote rows as publication.
@dataclass(frozen=True)
class Revision(Overview):
    exchange: Exchange

    @override
    def row(self, identity: str) -> Mapping[str, str]:
        return (
            self.exchange.response(
                "GET",
                "/rows/" +
                quote(
                    identity, safe=""
                ), {}
            ).fields("row")
        )

    @override
    def revise(self, identity: str, values: Mapping[str, str]) -> None:
        _ = self.exchange.response(
            "PUT",
            "/rows/" +
            quote(
                identity, safe=""
            ), {"values": dict(values)}
        )

    @override
    def remove(self, identity: str) -> None:
        _ = self.exchange.response(
            "DELETE",
            "/rows/" +
            quote(
                identity, safe=""
            ), {}
        )
