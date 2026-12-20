from collections.abc import Iterable
from dataclasses import dataclass
from typing import override
from wsgiref.types import StartResponse, WSGIEnvironment

from suplaper.website import Website


# The GUI owns both browser routes and its internal publication API.
@dataclass(frozen=True)
class Routes(Website):
    browser: Website
    service: Website

    @override
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        if environ["PATH_INFO"].startswith("/api/"):
            return self.service(
                {
                    **environ,
                    "PATH_INFO": environ["PATH_INFO"].removeprefix("/api")
                },
                start_response
            )
        return self.browser(
            environ, start_response
        )
