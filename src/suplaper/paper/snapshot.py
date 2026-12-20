from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
import json
from typing import override

from suplaper.paper import Paper


# An immutable snapshot of the original Semantic Scholar metadata.
@dataclass(frozen=True)
class Snapshot(Paper):
    content: str

    @override
    def identity(self) -> str:
        value: object = (
            json.loads(self.content)
            .get("paperId")
        )
        if not isinstance(value, str) or not value:
            raise ValueError("Semantic Scholar article has no paperId")
        return value

    @override
    def metadata(self) -> str:
        return self.content

    @override
    def date(self) -> date:
        document: dict[str, object] = json.loads(self.content)
        value = document.get("publicationDate")
        if value is not None:
            if not isinstance(
                value, str
            ):
                raise ValueError("Semantic Scholar publication date is not text")
            return date.fromisoformat(value)
        year = document.get("year")
        if not isinstance(year, int) or isinstance(year, bool):
            raise ValueError("Semantic Scholar article has no publication year")
        return date(
            year, 1, 1
        )

    @override
    def text(self) -> str:
        value: object = (
            json.loads(self.content)
            .get("abstract")
        )
        if value is None:
            return ""
        if not isinstance(
            value, str
        ):
            raise ValueError("Semantic Scholar abstract is not text")
        return value

    @override
    def cells(self) -> Mapping[str, str]:
        document: dict[str, object] = json.loads(self.content)
        pdf: dict[str, object] = json.loads(self.content).get("openAccessPdf") or {}
        values = {
            "title": document.get("title"),
            "pdf": pdf.get("url"),
            "venue": document.get("venue"),
            "year": document.get("year"),
            "citations": document.get("citationCount"),
        }
        return {name: "" if value is None else str(value) for name, value in values.items()}
