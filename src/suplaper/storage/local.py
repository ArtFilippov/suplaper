from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from io import BytesIO
import json
from typing import override

from suplaper.storage.exchange import Exchange
from suplaper.storage.message import Message
from suplaper.storage.messages import Messages
from suplaper.website import Website


# An in-process JSON exchange with a real service boundary, without network I/O.
@dataclass(frozen=True)
class Local(Exchange):
    website: Website
    messages: Messages

    @override
    def response(self, method: str, path: str, content: Mapping[str, object]) -> Message:
        statuses: list[str] = []
        chunks: list[bytes] = []

        def respond(status: str, headers: Sequence[Sequence[str]], exc_info: object = None) -> Callable[[bytes], None]:
            statuses.append(status)
            return chunks.append

        payload = (
            json.dumps(
                dict(content)
            ).encode("utf-8")
        )
        with BytesIO(payload) as stream:
            chunks.extend(
                self.website(
                    {
                        "REQUEST_METHOD": method,
                        "PATH_INFO": path,
                        "CONTENT_LENGTH": str(
                            len(payload)
                        ),
                        "wsgi.input": stream
                    },
                    respond
                )
            )
        result = (
            b"".join(chunks)
            .decode("utf-8")
        )
        status = int(
            statuses[0].split()[0]
        )
        if status == 404:
            raise LookupError(result)
        if status == 400:
            raise ValueError(result)
        if status >= 400:
            raise OSError(result)
        return self.messages(result)
