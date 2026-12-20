from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPException
import json
from time import sleep
from typing import override
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import OpenerDirector, Request

from suplaper.catalog.search import Search


# A paced connection to the real Semantic Scholar bulk-search endpoint.
@dataclass(frozen=True)
class Endpoint(Search):
    connection: OpenerDirector
    key: str
    timeout: float
    pause: float

    @override
    def page(self, parameters: Mapping[str, str]) -> dict[str, list[object] | str | int | None]:
        sleep(self.pause)
        request = Request(
            "https://api.semanticscholar.org/graph/v1/paper/search/bulk?" + urlencode(parameters),
            headers={
                "User-Agent": "suplaper/0.1",
                **({"x-api-key": self.key} if self.key else {})
            }
        )
        try:
            try:
                with self.connection.open(
                    request, timeout=self.timeout
                ) as response:
                    return json.load(response)
            except HTTPError as exception:
                with exception:
                    raise ValueError(f"Semantic Scholar HTTP {exception.code}: {exception.read().decode('utf-8', errors='replace')}") from exception
        except HTTPException as exception:
            raise ValueError(f"Semantic Scholar HTTP transport failed: {exception}") from exception
