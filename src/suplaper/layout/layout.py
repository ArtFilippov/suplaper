from collections.abc import Mapping
from typing import Protocol

from suplaper.paper import Paper


# The overview's columns and the structural contract of an analysis.
class Layout(Protocol):
    def columns(self) -> Mapping[str, str]: ...

    def analysis(self, values: Mapping[str, object]) -> Mapping[str, str]: ...

    def row(
        self, paper: Paper, result: Mapping[str, object], *, added: str, comment: str
    ) -> Mapping[str, str]: ...
