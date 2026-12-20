from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from sqlite3 import Error
from typing import override
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.gui import Gui
from suplaper.website import Website
from suplaper.workflow import Workflow


# The local HTTP entry point for the coordinator and the independent HTML GUI.
@dataclass(frozen=True)
class Application(Website):
    workflow: Workflow
    gui: Gui

    @override
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        headers: list[tuple[str, str]] = []
        try:
            match (environ["REQUEST_METHOD"], environ["PATH_INFO"]):
                case ("GET", "/"):
                    status, content = "200 OK", self.gui.page()
                case ("POST", "/cycle"):
                    self.workflow.run()
                    status, content = "303 See Other", ""
                    headers.append(
                        (
                            "Location", "/"
                        )
                    )
                case _:
                    status, content = "404 Not Found", "Страница не найдена"
        except (OSError, ValueError, Error) as exception:
            status, content = "502 Bad Gateway", f"Сбой обработки: {escape(str(exception))}"
        payload = content.encode("utf-8")
        _ = start_response(
            status,
            [
                *headers,
                (
                    "Content-Type", "text/html; charset=utf-8"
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
