from collections.abc import Mapping
from typing import Protocol


# A page of source metadata and its continuation token at the HTTP boundary.
class Search(Protocol):
    def page(self, parameters: Mapping[str, str]) -> dict[str, list[object] | str | int | None]: ...
