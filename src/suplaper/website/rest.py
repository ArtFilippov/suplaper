from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import json
from sqlite3 import Error
from typing import override
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.storage.messages import Messages
from suplaper.website.command import Command
from suplaper.website.query import Query
from suplaper.website import Website


# The service HTTP boundary resolves commands and queries without exposing resources.
@dataclass(frozen=True)
class Rest(Website):
    queries: Mapping[str, Query]
    commands: Mapping[str, Command]
    messages: Messages

    @override
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        root, _, identity = (
            environ["PATH_INFO"].removeprefix("/")
            .partition("/")
        )
        route = environ["REQUEST_METHOD"] + " /" + root
        try:
            size = int(environ.get("CONTENT_LENGTH") or "0")
            message = self.messages(environ["wsgi.input"].read(size).decode("utf-8") if size else "{}")
            if route in self.queries:
                content = self.queries[route](
                    identity, message
                )
            elif route in self.commands:
                self.commands[route](
                    identity, message
                )
                content = {}
            else:
                raise LookupError(f"Service route {route} is not available")
            status = "200 OK"
        except LookupError as exception:
            status, content = "404 Not Found", {"error": str(exception)}
        except ValueError as exception:
            status, content = "400 Bad Request", {"error": str(exception)}
        except (OSError, Error) as exception:
            status, content = "503 Service Unavailable", {"error": str(exception)}
        payload = (
            json.dumps(
                dict(content),
                ensure_ascii=False
            ).encode("utf-8")
        )
        _ = start_response(
            status,
            [
                (
                    "Content-Type", "application/json; charset=utf-8"
                ),
                (
                    "Content-Length",
                    str(
                        len(payload)
                    )
                )
            ]
        )
        return [payload]
