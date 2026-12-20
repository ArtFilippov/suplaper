from collections.abc import Iterable
from dataclasses import dataclass
from typing import override
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.website import Website


# A document website fake with real HTTP delivery and an unavailable resource.
@dataclass(frozen=True)
class Document(Website):
    payload: bytes

    @override
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        _ = start_response(
            "404 Not Found" if environ["PATH_INFO"] == "/missing" else "200 OK",
            [
                (
                    "Content-Type", "application/pdf"
                )
            ]
        )
        return [self.payload]
