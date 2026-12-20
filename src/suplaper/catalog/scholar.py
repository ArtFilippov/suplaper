from dataclasses import dataclass
import json
from typing import override
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import OpenerDirector, Request

from suplaper.catalog import Catalog
from suplaper.documents import Documents
from suplaper.paper import Paper


# A single article from the real Semantic Scholar bulk-search endpoint.
@dataclass(frozen=True)
class Scholar(Catalog):
    connection: OpenerDirector
    documents: Documents
    key: str
    timeout: float

    @override
    def paper(self, query: str) -> Paper:
        parameters = urlencode(
            {
                "query": query,
                "sort": "citationCount:desc",
                "fields": "paperId,title,abstract,venue,year,citationCount,openAccessPdf,publicationDate,authors,url,externalIds"
            }
        )
        request = Request(
            "https://api.semanticscholar.org/graph/v1/paper/search/bulk?" + parameters,
            headers={
                "User-Agent": "suplaper/0.1",
                **({"x-api-key": self.key} if self.key else {})
            }
        )
        try:
            response = self.connection.open(
                request, timeout=self.timeout
            )
        except HTTPError as exception:
            with exception:
                raise ValueError(f"Semantic Scholar HTTP {exception.code}: {exception.read().decode('utf-8', errors='replace')}") from exception
        with response:
            document: dict[str, object] = json.load(response)
        data = document.get("data")
        if not isinstance(
            data, list
        ):
            raise ValueError("Semantic Scholar search response has no article list")
        if not data:
            raise ValueError(f"Semantic Scholar found no articles for {query!r}")
        if not isinstance(
            data[0], dict
        ):
            raise ValueError("Semantic Scholar search result is not an article")
        return self.documents.paper(
            json.dumps(
                data[0], ensure_ascii=False
            ).encode("utf-8")
        )
