from collections.abc import Mapping
from dataclasses import dataclass
from typing import override
from urllib.parse import parse_qs
from wsgiref.types import WSGIEnvironment

from suplaper.website.form import Form


# The UTF-compatible URL encoding of browser row identities and manual fields.
@dataclass(frozen=True)
class Urlencoded(Form):
    encoding: str

    @override
    def identity(self, environ: WSGIEnvironment) -> str:
        values = parse_qs(
            environ.get(
                "QUERY_STRING", ""
            ),
            keep_blank_values=True
        )
        if set(values) != {"paperId"} or len(values["paperId"]) != 1 or not values["paperId"][0]:
            raise ValueError("Exactly one nonempty paperId is required")
        return values["paperId"][0]

    @override
    def fields(self, environ: WSGIEnvironment) -> Mapping[str, str]:
        values = parse_qs(
            environ["wsgi.input"].read(
                int(environ.get("CONTENT_LENGTH") or "0")
            ).decode(self.encoding),
            keep_blank_values=True, strict_parsing=True
        )
        if any(len(value) != 1 for value in values.values()):
            raise ValueError("Repeated form fields are not allowed")
        return {name: value[0] for name, value in values.items()}
