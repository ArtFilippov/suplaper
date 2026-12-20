from collections.abc import Mapping
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from suplaper.gui import Gui
from suplaper.storage.exchange import Exchange


# The original GUI contract over the independently hosted GUI's JSON API.
@dataclass(frozen=True)
class Remote(Gui):
    exchange: Exchange

    @override
    def publish(self, identity: str) -> None:
        _ = self.exchange.response(
            "POST",
            "/api/publications/" +
            quote(
                identity, safe=""
            ), {}
        )

    @override
    def page(self) -> str:
        return (
            self.exchange.response(
                "GET", "/api/page", {}
            ).text("html")
        )

    @override
    def form(self, identity: str) -> str:
        return (
            self.exchange.response(
                "GET",
                "/api/forms/" +
                quote(
                    identity, safe=""
                ), {}
            ).text("html")
        )

    @override
    def revise(self, identity: str, values: Mapping[str, str]) -> None:
        _ = self.exchange.response(
            "PUT",
            "/api/revisions/" +
            quote(
                identity, safe=""
            ), {"values": dict(values)}
        )

    @override
    def remove(self, identity: str) -> None:
        _ = self.exchange.response(
            "DELETE",
            "/api/rows/" +
            quote(
                identity, safe=""
            ), {}
        )
