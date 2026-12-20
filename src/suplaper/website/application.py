from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from sqlite3 import Error
from typing import override
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.gui import Gui
from suplaper.website import Website
from suplaper.website.form import Form
from suplaper.workflow import Workflow


# The local HTTP entry point for the coordinator and the independent HTML GUI.
@dataclass(frozen=True)
class Application(Website):
    workflow: Workflow
    gui: Gui
    form: Form

    @override
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        headers: list[tuple[str, str]] = []
        try:
            match (environ["REQUEST_METHOD"], environ["PATH_INFO"]):
                case ("GET", "/"):
                    status, content = "200 OK", self.gui.page()
                case ("GET", "/edit"):
                    status, content = "200 OK", self.gui.form(
                        self.form.identity(environ)
                    )
                case ("POST", "/save"):
                    self.gui.revise(
                        self.form.identity(environ),
                        self.form.fields(environ)
                    )
                    status, content = "303 See Other", ""
                case ("POST", "/delete"):
                    self.gui.remove(
                        self.form.identity(environ)
                    )
                    status, content = "303 See Other", ""
                case ("POST", "/cycle"):
                    self.workflow.run()
                    status, content = "303 See Other", ""
                case _:
                    status, content = "404 Not Found", "Страница не найдена"
        except LookupError as exception:
            status, content = "404 Not Found", escape(
                str(exception)
            )
        except ValueError as exception:
            status = "502 Bad Gateway" if environ["PATH_INFO"] == "/cycle" else "400 Bad Request"
            content = f"Сбой обработки: {escape(str(exception))}"
        except (OSError, Error) as exception:
            status, content = "502 Bad Gateway", f"Сбой обработки: {escape(str(exception))}"
        if status == "303 See Other":
            headers.append(
                (
                    "Location", "/"
                )
            )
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
