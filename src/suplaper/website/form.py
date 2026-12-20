from collections.abc import Mapping
from typing import Protocol
from wsgiref.types import WSGIEnvironment


# Browser form data decoded at the HTTP boundary.
class Form(Protocol):
    def identity(self, environ: WSGIEnvironment) -> str: ...

    def fields(self, environ: WSGIEnvironment) -> Mapping[str, str]: ...
