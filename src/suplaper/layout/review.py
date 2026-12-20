from collections.abc import Mapping
from dataclasses import dataclass
from typing import override

from suplaper.layout import Layout
from suplaper.paper import Paper


# The ordered, eighteen-column schema of the single literature overview.
@dataclass(frozen=True)
class Review(Layout):
    labels: Mapping[str, str]

    @override
    def columns(self) -> Mapping[str, str]:
        return dict(self.labels)

    @override
    def analysis(self, values: Mapping[str, object]) -> Mapping[str, str]:
        if set(values) != set(list(self.labels)[6:-1]):
            raise ValueError("Analysis does not contain exactly the eleven required fields")
        if any(not isinstance(value, str) for value in values.values()):
            raise ValueError("Analysis fields must be strings; empty strings are allowed")
        return {name: value for name, value in values.items() if isinstance(value, str)}

    @override
    def row(
        self, paper: Paper, result: Mapping[str, object], *, added: str, comment: str
    ) -> Mapping[str, str]:
        return {
            "paperId": paper.identity(),
            "added": added,
            **paper.cells(),
            **self.analysis(result),
            "comment": comment,
        }
