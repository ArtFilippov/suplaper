from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import override
from urllib.parse import quote

from suplaper.documents import Documents
from suplaper.paper import Paper
from suplaper.storage import Storage
from suplaper.storage.exchange import Exchange


# The unchanged article and publication contract over Storage REST.
@dataclass(frozen=True)
class Remote(Storage):
    exchange: Exchange
    documents: Documents

    @override
    def prepare(self) -> None:
        _ = self.exchange.response(
            "POST", "/schema", {}
        )

    @override
    def save(self, paper: Paper) -> None:
        _ = self.exchange.response(
            "POST", "/papers", {"metadata": paper.metadata()}
        )

    @override
    def papers(self) -> Sequence[Paper]:
        return [self.documents.paper(content.encode("utf-8")) for content in self.exchange.response("GET", "/papers", {}).strings("papers")]

    @override
    def paper(self, identity: str) -> Paper:
        return self.documents.paper(
            self.exchange.response(
                "GET",
                "/papers/" +
                quote(
                    identity, safe=""
                ), {}
            ).text("metadata")
            .encode("utf-8")
        )

    @override
    def ready(self, identity: str) -> bool:
        return (
            self.exchange.response(
                "GET",
                "/analyses/" +
                quote(
                    identity, safe=""
                ), {}
            ).flag("ready")
        )

    @override
    def complete(self, identity: str, result: Mapping[str, object]) -> None:
        _ = self.exchange.response(
            "PUT",
            "/analyses/" +
            quote(
                identity, safe=""
            ), {"result": dict(result)}
        )

    @override
    def publish(self, identity: str) -> None:
        _ = self.exchange.response(
            "POST",
            "/rows/" +
            quote(
                identity, safe=""
            ), {}
        )

    @override
    def rows(self) -> Sequence[Mapping[str, str]]:
        return (
            self.exchange.response(
                "GET", "/rows", {}
            ).rows("rows")
        )

    @override
    def retain(self, identity: str, text: str) -> None:
        _ = self.exchange.response(
            "PUT",
            "/texts/" +
            quote(
                identity, safe=""
            ), {"text": text}
        )

    @override
    def fail(self, identity: str, reason: str) -> None:
        _ = self.exchange.response(
            "POST",
            "/failures/" +
            quote(
                identity, safe=""
            ), {"reason": reason}
        )

    @override
    def failures(self, identity: str) -> Sequence[Mapping[str, str]]:
        return (
            self.exchange.response(
                "GET",
                "/failures/" +
                quote(
                    identity, safe=""
                ), {}
            ).rows("failures")
        )
