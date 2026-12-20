from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
import json
from typing import override

from suplaper.catalog import Catalog
from suplaper.catalog.search import Search
from suplaper.documents import Documents
from suplaper.paper import Paper


# Articles from every page of the real Semantic Scholar bulk search.
@dataclass(frozen=True)
class Scholar(Catalog):
    search: Search
    documents: Documents

    @override
    def papers(self, query: str, start: date, end: date) -> Iterable[Paper]:
        parameters = {
            "query": query,
            "sort": "paperId:asc",
            "publicationDateOrYear": f"{start.isoformat()}:{end.isoformat()}",
            "fields": "paperId,title,abstract,venue,year,citationCount,openAccessPdf,publicationDate,authors,url,externalIds"
        }
        tokens: set[str] = set()
        while True:
            document = self.search.page(parameters)
            data = document.get("data")
            if not isinstance(
                data, list
            ):
                raise ValueError("Semantic Scholar search response has no article list")
            for entry in data:
                if not isinstance(
                    entry, dict
                ):
                    raise ValueError("Semantic Scholar search result is not an article")
                paper = self.documents.paper(
                    json.dumps(
                        entry, ensure_ascii=False
                    ).encode("utf-8")
                )
                if start <= paper.date() <= end:
                    yield paper
            token = document.get(
                "token", ""
            )
            if token is None or token == "":
                return
            if not isinstance(token, str) or token in tokens:
                raise ValueError("Semantic Scholar returned an invalid pagination token")
            tokens.add(token)
            parameters["token"] = token
