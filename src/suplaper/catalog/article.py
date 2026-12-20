from dataclasses import dataclass, field
from http.client import HTTPException
from time import sleep
from typing import override
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import OpenerDirector, Request

from suplaper.catalog.metadata import Metadata
from suplaper.documents import Documents
from suplaper.paper import Paper


# The source metadata of one Semantic Scholar article, without a local catalogue.
@dataclass(frozen=True)
class Article(Metadata):
    connection: OpenerDirector
    key: str
    timeout: float
    pause: float
    documents: Documents = field(kw_only=True)

    @override
    def __call__(self, identity: str) -> Paper:
        sleep(self.pause)
        url = ("https://api.semanticscholar.org/graph/v1/paper/" +
               quote(
                   identity, safe=""
               ))
        parameters = {"fields": "paperId,title,abstract,venue,year,citationCount,openAccessPdf,publicationDate,authors,url,externalIds"}
        request = Request(
            url + "?" + urlencode(parameters),
            headers={
                "User-Agent": "suplaper/0.1",
                **({"x-api-key": self.key} if self.key else {})
            }
        )
        try:
            with self.connection.open(
                request, timeout=self.timeout
            ) as response:
                return self.documents.paper(
                    response.read()
                )
        except HTTPError as exception:
            with exception:
                raise ValueError(f"Semantic Scholar HTTP {exception.code}: {exception.read().decode('utf-8', errors='replace')}") from exception
        except HTTPException as exception:
            raise ValueError(f"Semantic Scholar HTTP transport failed: {exception}") from exception
